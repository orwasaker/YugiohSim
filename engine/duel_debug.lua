local enabled = false
local summon_limit
local activation_permissions = {}
local limits = setmetatable({}, {__mode = "k"})
local set_count_limit = Effect.SetCountLimit

-- The native procedures still own the release, zone checks, and summon.
local tribute_counts = {[25833572] = 3, [48948935] = 2}

local function allow_tribute_substitutes(card, effect)
    local count = tribute_counts[card:GetOriginalCode()]
    if not count or effect:GetCode() ~= EFFECT_SPSUMMON_PROC or effect:GetRange() ~= LOCATION_HAND then return end
    local condition, target = effect:GetCondition(), effect:GetTarget()
    local zone_check = aux.ChkfMMZ(1)
    effect:SetCondition(function(e, c, ...)
        if not c or not enabled or c:GetControler() ~= 0 then return condition(e, c, ...) end
        return aux.SelectUnselectGroup(Duel.GetReleaseGroup(0), e, 0, count, count, zone_check, 0)
    end)
    effect:SetTarget(function(e, tp, eg, ep, ev, re, r, rp, c)
        if not enabled or tp ~= 0 then return target(e, tp, eg, ep, ev, re, r, rp, c) end
        local materials = aux.SelectUnselectGroup(Duel.GetReleaseGroup(tp), e, tp, count, count,
            zone_check, 1, tp, HINTMSG_RELEASE, nil, nil, true)
        if #materials ~= count then return false end
        materials:KeepAlive()
        e:SetLabelObject(materials)
        return true
    end)
end

-- Relax the material predicates while leaving the Fusion procedure and spell's
-- candidate pool, required counts, zones and restrictions in place.
local function allow_fusion_substitutes(predicate)
    return function(card, fusion, sub, sub2, pool, picked, player, contact, summon_type)
        if enabled and player == 0 and fusion:GetControler() == 0 and summon_type ~= 0 and card:IsMonster() then
            return true
        end
        return predicate(card, fusion, sub, sub2, pool, picked, player, contact, summon_type)
    end
end

for _, name in ipairs({"ConditionMix", "OperationMix", "ConditionMixRep", "OperationMixRep",
                        "ConditionMixRepUnfix", "OperationMixRepUnfix"}) do
    local original = Fusion[name]
    local repeated = name:sub(-3) == "Rep"
    local variable = name:sub(-5) == "Unfix"
    Fusion[name] = function(insf, sub, ...)
        local rules = {...}
        if repeated then rules[1] = allow_fusion_substitutes(rules[1]) end
        for index = repeated and 4 or (variable and 3 or 1), #rules do
            local rule = rules[index]
            rules[index] = variable and {allow_fusion_substitutes(rule[1]), rule[2], rule[3]}
                or allow_fusion_substitutes(rule)
        end
        return original(insf, sub, table.unpack(rules))
    end
end

local function restore_definition(effect, limit)
    local key = limit.code
    if limit.index ~= 0 then key = {key, limit.index} end
    set_count_limit(effect, limit.maximum, key, limit.flags)
end

-- Track registered effects, including clones and effects created mid-duel.
local function track_count_limit(effect, player)
    if limits[effect] then return end
    local _, maximum, code, flags, index = effect:GetCountLimit()
    local excluded = EFFECT_COUNT_CODE_DUEL | EFFECT_COUNT_CODE_CHAIN
    if maximum > 0 and flags & excluded == 0 and effect:IsActivated() then
        limits[effect] = {player = player, maximum = maximum, code = code, flags = flags, index = index}
    end
end

local function refresh_limit(effect, limit, active)
    local handler = effect:GetHandler()
    local player = limit.player
    if player == nil and handler then player = handler:GetControler() end
    if active and player == 0 then
        local remaining = effect:GetCountLimit()
        if limit.turn == nil then
            limit.turn = Duel.GetTurnCount()
            limit.remaining = remaining
        end
        -- Use a local counter while debugging so shared card-name counts stay intact.
        if remaining ~= 255 then set_count_limit(effect, 255) end
    elseif limit.turn ~= nil then
        restore_definition(effect, limit)
        if limit.code == 0 and limit.flags == 0 and limit.turn == Duel.GetTurnCount() then
            effect:UseCountLimit(0, limit.maximum - limit.remaining)
        end
        limit.turn = nil
    end
end

local function refresh_limits()
    for effect, limit in pairs(limits) do
        if effect:IsDeleted() then
            limits[effect] = nil
        else
            refresh_limit(effect, limit, enabled)
        end
    end
end

local clone_effect = Effect.Clone
function Effect.Clone(effect)
    local clone = clone_effect(effect)
    local limit = limits[effect]
    if limit and limit.turn ~= nil then restore_definition(clone, limit) end
    return clone
end

local register_card_effect = Card.RegisterEffect
function Card.RegisterEffect(card, effect, ...)
    allow_tribute_substitutes(card, effect)
    local result = register_card_effect(card, effect, ...)
    track_count_limit(effect)
    if enabled and limits[effect] then refresh_limit(effect, limits[effect], true) end
    return result
end

local register_duel_effect = Duel.RegisterEffect
function Duel.RegisterEffect(effect, player, ...)
    local result = register_duel_effect(effect, player, ...)
    track_count_limit(effect, player)
    if enabled and limits[effect] then refresh_limit(effect, limits[effect], true) end
    return result
end

-- A genuine Flip Summon must go through the native idle-command processor;
-- Duel.ChangePosition would only perform an effect-driven flip. Relax just the
-- per-turn status flags for the human's face-down monsters in Debug Mode.
-- Keep the previous bits so turning Debug Mode off reinstates normal locks.
local flip_locks = {}
local position_turn_flags = {STATUS_SET_TURN, STATUS_SUMMON_TURN,
    STATUS_SPSUMMON_TURN, STATUS_FLIP_SUMMON_TURN, STATUS_FORM_CHANGED}
local function restore_flip_lock(card, saved, turn)
    if saved.turn == turn and card:IsLocation(LOCATION_MZONE)
        and card:GetFieldID() == saved.field_id then
        for flag in pairs(saved.flags) do card:SetStatus(flag, true) end
    end
end

local function refresh_flip_locks()
    if not enabled and next(flip_locks) == nil then return end
    local turn = Duel.GetTurnCount()
    local phase = Duel.GetCurrentPhase()
    local active = enabled and Duel.GetTurnPlayer() == 0
        and (phase == PHASE_MAIN1 or phase == PHASE_MAIN2)
    for card, saved in pairs(flip_locks) do
        if not active or saved.turn ~= turn or not card:IsLocation(LOCATION_MZONE)
            or card:GetFieldID() ~= saved.field_id or card:GetControler() ~= 0 or card:IsFaceup() then
            restore_flip_lock(card, saved, turn)
            flip_locks[card] = nil
        end
    end
    if not active then return end
    for card in aux.Next(Duel.GetFieldGroup(0, LOCATION_MZONE, 0)) do
        if card:IsFacedown() then
            local saved = flip_locks[card]
            for _, flag in ipairs(position_turn_flags) do
                if card:IsStatus(flag) then
                    if not saved then
                        saved = {turn = turn, field_id = card:GetFieldID(), flags = {}}
                        flip_locks[card] = saved
                    end
                    saved.flags[flag] = true
                    card:SetStatus(flag, false)
                end
            end
        end
    end
end

-- Native activation checks inspect STATUS_SET_TURN directly. Preserve the
-- lock for the same card instance so disabling Debug restores normal rules.
local backrow_locks = {}
local function refresh_backrow_locks()
    local turn = Duel.GetTurnCount()
    for card,saved in pairs(backrow_locks) do
        local same = card:IsLocation(LOCATION_SZONE) and card:GetFieldID()==saved.id and card:IsFacedown()
        if not same or saved.turn~=turn or not enabled or card:GetControler()~=0 then
            if same and saved.turn==turn then card:SetStatus(STATUS_SET_TURN,true) end
            backrow_locks[card]=nil
        end
    end
    if not enabled then return end
    for card in aux.Next(Duel.GetFieldGroup(0,LOCATION_SZONE,0)) do
        if card:IsFacedown() and (card:IsType(TYPE_TRAP) or card:IsType(TYPE_QUICKPLAY)) and card:IsStatus(STATUS_SET_TURN) then
            backrow_locks[card]={turn=turn,id=card:GetFieldID()}
            card:SetStatus(STATUS_SET_TURN,false)
        end
    end
end

local adjust = Effect.GlobalEffect()
adjust:SetType(EFFECT_TYPE_FIELD | EFFECT_TYPE_CONTINUOUS)
adjust:SetCode(EVENT_ADJUST)
adjust:SetOperation(function()
    if enabled then refresh_limits() end
    refresh_flip_locks()
    refresh_backrow_locks()
end)
Duel.RegisterEffect(adjust, 0)

local coin = Effect.GlobalEffect()
coin:SetType(EFFECT_TYPE_FIELD | EFFECT_TYPE_CONTINUOUS)
coin:SetCode(EFFECT_TOSS_COIN_CHOOSE)
coin:SetCondition(function(_, _, _, player) return enabled and player == 0 end)
coin:SetOperation(function(_, _, _, _, count)
    local results = {}
    for index = 1, count do
        local choice = Duel.SelectOption(0, 0x59530010, 0x59530011)
        results[index] = choice == 0 and COIN_HEADS or COIN_TAILS
    end
    Duel.SetCoinResult(table.unpack(results))
end)
Duel.RegisterEffect(coin, 0)

local function add_command(description, condition, operation)
    local command = Effect.GlobalEffect()
    command:SetType(EFFECT_TYPE_FIELD | EFFECT_TYPE_CONTINUOUS)
    command:SetCode(EVENT_FREE_CHAIN)
    command:SetDescription(description)
    command:SetCondition(function()
        return Duel.GetTurnPlayer() == 0 and condition()
    end)
    command:SetOperation(operation)
    Duel.RegisterEffect(command, 0)
end

add_command(0x59530001, function() return not enabled end, function()
    summon_limit = Effect.GlobalEffect()
    summon_limit:SetType(EFFECT_TYPE_FIELD)
    summon_limit:SetCode(EFFECT_SET_SUMMON_COUNT_LIMIT)
    summon_limit:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
    summon_limit:SetTargetRange(1, 0)
    summon_limit:SetValue(0x7fffff00)
    Duel.RegisterEffect(summon_limit, 0)
    enabled = true
    for _,code in ipairs({EFFECT_TRAP_ACT_IN_SET_TURN, EFFECT_QP_ACT_IN_SET_TURN}) do
        local permission = Effect.GlobalEffect()
        permission:SetType(EFFECT_TYPE_FIELD)
        permission:SetCode(code)
        permission:SetTargetRange(LOCATION_SZONE,0)
        Duel.RegisterEffect(permission,0)
        activation_permissions[#activation_permissions+1] = permission
    end
    refresh_limits()
    refresh_flip_locks()
    refresh_backrow_locks()
end)

add_command(0x59530002, function() return enabled end, function()
    summon_limit:Reset()
    summon_limit = nil
    enabled = false
    for _,permission in ipairs(activation_permissions) do permission:Reset() end
    activation_permissions = {}
    refresh_limits()
    refresh_flip_locks()
    refresh_backrow_locks()
end)

local function add_pile_command(description, location)
    add_command(description, function()
        return enabled and Duel.GetFieldGroupCount(0, location, 0) > 0
    end, function()
        local group = Duel.GetFieldGroup(0, location, 0)
        local cards = {}
        for card in aux.Next(group) do cards[#cards + 1] = card end
        table.sort(cards, function(a, b) return a:GetSequence() > b:GetSequence() end)
        local options = {}
        for index, card in ipairs(cards) do
            -- Carry the original pile slot separately from the menu's sorted index.
            options[index] = (0x5953 << 48) | (card:GetSequence() << 40) | (location << 32) | card:GetOriginalCode()
        end
        options[#cards + 1] = 0x59530012
        local card = cards[Duel.SelectOption(0, table.unpack(options)) + 1]
        if card then
            Duel.DisableShuffleCheck()
            Duel.SendtoHand(card, 0, REASON_RULE)
        end
    end)
end

add_pile_command(0x59530003, LOCATION_DECK)
add_pile_command(0x59530004, LOCATION_GRAVE)

-- Return up to five random cards from the Graveyard and banished zone to the
-- Deck.  This is a debug/test action; the native MOVE messages are preserved
-- so the frontend can animate each departure using the normal pile paths.
add_command(0x59530042, function()
    return Duel.GetFieldGroupCount(0, LOCATION_GRAVE|LOCATION_REMOVED, 0) > 0
end, function()
    local group = Duel.GetFieldGroup(0, LOCATION_GRAVE|LOCATION_REMOVED, 0)
    local count = math.min(5, group:GetCount())
    if count <= 0 then return end
    local picked = Duel.RandomSelect(0, group, count)
    -- Send the native Group in one operation; mutating the Group while
    -- iterating it can invalidate the core's card references and stop a duel.
    Duel.SendtoDeck(picked, 0, SEQ_DECKTOP, REASON_RULE)
    Duel.ShuffleDeck(0)
end)


-- Debug-only battle position toggle. Native voluntary reposition commands
-- cannot be offered twice in a turn or on a newly summoned monster. Use a
-- separate rule operation for those cases, keeping normal commands intact.
-- Each description encodes its real field slot for the existing UI action.
local function debug_position_card(slot)
    if not enabled or Duel.GetTurnPlayer() ~= 0 then return nil end
    local phase = Duel.GetCurrentPhase()
    if phase ~= PHASE_MAIN1 and phase ~= PHASE_MAIN2 then return nil end
    local card = Duel.GetFieldCard(0, LOCATION_MZONE, slot)
    if not card or not card:IsFaceup() or card:IsType(TYPE_LINK) then return nil end
    if (EFFECT_CANNOT_CHANGE_POSITION and card:IsHasEffect(EFFECT_CANNOT_CHANGE_POSITION))
        or (EFFECT_CANNOT_CHANGE_POS_E and card:IsHasEffect(EFFECT_CANNOT_CHANGE_POS_E)) then return nil end
    return card
end

local function add_position_command(slot)
    add_command(0x59530020 + slot, function()
        return debug_position_card(slot) ~= nil
    end, function()
        local card = debug_position_card(slot)
        if card then
            local position = card:IsAttackPos() and POS_FACEUP_DEFENSE or POS_FACEUP_ATTACK
            Duel.ChangePosition(card, position)
        end
    end)
end
for slot = 0, 6 do add_position_command(slot) end
