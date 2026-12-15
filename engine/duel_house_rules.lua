-- Player-zero house rules. The Python bridge supplies the enabled switches.
-- Only plain preference values are updated from the host while the core waits.
local requested = YugiohSimHouseRules
local normal_limit = nil
local grave_enabled = requested.grave_tribute
local generic_enabled = requested.generic
local stat_fusion = requested.stat_fusion

-- Keep real card data intact. Only Lua eligibility predicates are relaxed.
-- Install before card scripts load so Card.IsRace/IsAttribute/IsSetCard
-- references captured by filters use the same duel-local wrappers.
local function generic_monster(c)
    return generic_enabled and c:IsControler(0) and c:IsType(TYPE_MONSTER)
end
local function wrap_predicate(name, eligible)
    local original = Card[name]
    if type(original) ~= "function" then return end
    Card[name] = function(c, mask, ...)
        if mask ~= nil and mask ~= 0 and eligible(c) then return true end
        return original(c, mask, ...)
    end
end
wrap_predicate("IsRace", generic_monster)
wrap_predicate("IsAttribute", generic_monster)
wrap_predicate("IsSetCard", function(c)
    return generic_enabled and c:IsControler(0)
end)


-- Named material checks are made through IsSummonCode by the shared Fusion
-- procedures. Scope substitution to actual Fusion material checks, not
-- listed-material searches (sumtype=0), other summon types, or other players.
local original_summon_code = Card.IsSummonCode
if type(original_summon_code) == "function" then
    Card.IsSummonCode = function(c, fc, sumtype, player, ...)
        if generic_enabled and player == 0 and fc and fc:IsControler(0)
            and fc:IsType(TYPE_FUSION) and type(sumtype) == "number"
            and (sumtype & MATERIAL_FUSION) ~= 0
            and c:IsControler(0) and c:IsType(TYPE_MONSTER) then
            local level = c:GetLevel()
            for _, code in ipairs({...}) do
                if YugiohSimFusionLevels[code] == level then return true end
            end
        end
        return original_summon_code(c, fc, sumtype, player, ...)
    end
end

-- Fixed-count standard Fusion procedures: retain native group selection
-- and all material availability checks, but replace the individual filters.
local function stat_material(c,fc)
    return c:IsControler(0) and c:IsType(TYPE_MONSTER)
end
local function stat_goal(tp,sg,fc)
    local atk,def=fc:GetBaseAttack(),fc:GetBaseDefense()
    if atk<0 or def<0 then return false end
    local a,d=0,0
    for tc in aux.Next(sg) do
        a=a+math.max(0,tc:GetAttack())
        d=d+math.max(0,tc:GetDefense())
    end
    return a*2>=atk*3 and d*2>=def*3
end
local function wrap_fusion_builder(name)
    local original=Fusion[name]
    if type(original)~="function" then return end
    Fusion[name]=function(insf,sub,...)
        local standard=original(insf,sub,...)
        local filters={}
        for i=1,select("#",...) do filters[i]=stat_material end
        local alternate=original(false,false,table.unpack(filters))
        return function(e,...)
            local fc=e:GetHandler()
            if not stat_fusion or not fc:IsControler(0) or not fc:IsType(TYPE_FUSION)
                or fc:GetBaseAttack()<0 or fc:GetBaseDefense()<0 then
                return standard(e,...)
            end
            -- Do not alter listed-material queries or special contact procedures.
            local chk=select(name=="ConditionMix" and 3 or 9,...)
            if type(chk)~="number" or (chk & (FUSPROC_LISTEDMATS|FUSPROC_CONTACTFUS|FUSPROC_NOTFUSION))~=0 then
                return standard(e,...)
            end
            local prior=Fusion.CheckAdditional
            Fusion.CheckAdditional=function(tp,sg,fc,...)
                return stat_goal(tp,sg,fc) and (not prior or prior(tp,sg,fc,...))
            end
            local result=table.pack(alternate(e,...))
            Fusion.CheckAdditional=prior
            return table.unpack(result,1,result.n)
        end
    end
end
if Fusion then
    wrap_fusion_builder("ConditionMix")
    wrap_fusion_builder("OperationMix")
end

-- Ordinary Ritual Spells use paired target/operation builders. Keep both
-- branches native so activation, material selection and resolution agree.
-- The alternate branch removes only the target filter and fixed Level.
local function wrap_ritual_builder(name)
    local original=Ritual[name]
    if type(original)~="function" then return end
    Ritual[name]=function(...)
        local standard=original(...)
        local args=table.pack(...)
        -- Named-argument tables and specialized procedures are not converted
        -- here. Preserve custom material metrics and self-summon procedures.
        if type(args[1])=="table" or type(args[2])~="number" then return standard end
        local operation=name=="Operation"
        local requirement=operation and 12 or 11
        local selfarg=operation and 14 or 14
        if args[requirement]~=nil or args[selfarg] or (operation and args[10]~=nil) then
            return standard
        end
        args[1]=nil
        args[3]=nil
        local alternate=original(table.unpack(args,1,args.n))
        return function(e,tp,...)
            local handler=e:GetHandler()
            if generic_enabled and tp==0 and handler:IsType(TYPE_SPELL)
                and handler:IsType(TYPE_RITUAL) then
                return alternate(e,tp,...)
            end
            return standard(e,tp,...)
        end
    end
end
if Ritual then
    wrap_ritual_builder("Target")
    wrap_ritual_builder("Operation")
end

local function refresh_summon_limit()
    if normal_limit and not requested.normal_two then
        normal_limit:Reset()
        normal_limit = nil
    elseif not normal_limit and requested.normal_two then
        normal_limit = Effect.GlobalEffect()
        normal_limit:SetType(EFFECT_TYPE_FIELD)
        normal_limit:SetCode(EFFECT_SET_SUMMON_COUNT_LIMIT)
        normal_limit:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
        normal_limit:SetTargetRange(1,0)
        normal_limit:SetValue(2)
        Duel.RegisterEffect(normal_limit,0)
    end
end
refresh_summon_limit()

local draw = Effect.GlobalEffect()
draw:SetType(EFFECT_TYPE_FIELD)
draw:SetCode(EFFECT_DRAW_COUNT)
draw:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
draw:SetTargetRange(1,0)
draw:SetCondition(function() return requested.draw_two end)
draw:SetValue(2)
Duel.RegisterEffect(draw,0)

-- Use a real native command to rebuild stale summon choices at an idle prompt.
local refresh = Effect.GlobalEffect()
refresh:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
refresh:SetCode(EVENT_FREE_CHAIN)
refresh:SetDescription(0x59530040)
refresh:SetCondition(function() return Duel.GetTurnPlayer()==0 end)
refresh:SetOperation(function()
    refresh_summon_limit()
    grave_enabled = requested.grave_tribute
    generic_enabled = requested.generic
    stat_fusion = requested.stat_fusion
end)
Duel.RegisterEffect(refresh,0)

-- Create the granted card outside the board and move it directly to the hand.
local grant = Effect.GlobalEffect()
grant:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
grant:SetCode(EVENT_FREE_CHAIN)
grant:SetDescription(0x59530041)
grant:SetCondition(function() return Duel.GetTurnPlayer()==0 end)
grant:SetOperation(function()
    local code = YugiohSimOutsideCard
    YugiohSimOutsideCard = nil
    if not code then return end
    local c=Duel.CreateToken(0,code)
    if c:IsType(TYPE_FUSION|TYPE_SYNCHRO|TYPE_XYZ|TYPE_LINK) then
        Duel.SendtoDeck(c,0,SEQ_DECKTOP,REASON_RULE)
    else
        Duel.DisableShuffleCheck()
        Duel.SendtoHand(c,0,REASON_RULE)
    end
end)
Duel.RegisterEffect(grant,0)

local procedure_description = 0x5953500000000001
local selection_hint = 0x5953500000000002
local registered = {}

local function candidates(c, player, release_zones)
    local group = Duel.GetMatchingGroup(function(card)
        return card:IsType(TYPE_MONSTER|TYPE_SPELL|TYPE_TRAP) and card:IsAbleToRemoveAsCost()
    end,player,LOCATION_GRAVE,0,nil)
    local field = Duel.GetTributeGroup(c)
    if field then
        field:Match(Card.IsLocation,nil,LOCATION_MZONE)
        if release_zones then field:Match(aux.IsZone,nil,release_zones,player) end
        group:Merge(field)
    end
    return group
end

local function requirement(c, minc)
    local level = c:GetLevel()
    if level <= 4 then return 0 end
    return math.max(level >= 7 and 2 or 1, minc or 0)
end

local function group_check(units, zone)
    return function(group, _, player)
        local grave = group:Filter(Card.IsLocation,nil,LOCATION_GRAVE)
        local field = group:Filter(Card.IsLocation,nil,LOCATION_MZONE)
        local spells_traps = grave:FilterCount(Card.IsType,nil,TYPE_SPELL|TYPE_TRAP)
        local value = 2 * (#group - spells_traps) + spells_traps
        if value > units or #grave > 4 then return false,true end
        return value == units and Duel.GetMZoneCount(player,field,player,LOCATION_REASON_TOFIELD,zone or 0xff)>0
    end
end

local function condition(e,c,minc,zone,relzone)
    if not c then return true end
    if not grave_enabled or not c:IsControler(0) or not c:IsLocation(LOCATION_HAND) then return false end
    local count = requirement(c,minc)
    if count == 0 then return false end
    local group = candidates(c,0,relzone)
    return group:IsExists(Card.IsLocation,1,nil,LOCATION_GRAVE)
        and aux.SelectUnselectGroup(group,e,0,1,count*2,group_check(count*2,zone),0)
end

local function target(e,tp,eg,ep,ev,re,r,rp,chk,c,minc,zone,relzone)
    local units = requirement(c,minc)*2
    local group = candidates(c,tp,relzone)
    local check = group_check(units,zone)
    local chosen = aux.SelectUnselectGroup(group,e,tp,1,units,check,1,tp,selection_hint,check,check,
        Duel.IsSummonCancelable())
    if not check(chosen,e,tp) then return false end
    chosen:KeepAlive()
    e:SetLabelObject(chosen)
    return true
end

local function operation(e,tp,eg,ep,ev,re,r,rp,c)
    local chosen = e:GetLabelObject()
    local field = chosen:Filter(Card.IsLocation,nil,LOCATION_MZONE)
    local grave = chosen:Filter(Card.IsLocation,nil,LOCATION_GRAVE)
    c:SetMaterial(chosen)
    if #field>0 then Duel.Release(field,REASON_SUMMON|REASON_MATERIAL) end
    if #grave>0 then Duel.Remove(grave,POS_FACEUP,REASON_COST|REASON_SUMMON|REASON_MATERIAL) end
    chosen:DeleteGroup()
end

local function register_procedure(c, code, limit)
    if c:IsHasEffect(limit) then return end
    local proc = Effect.CreateEffect(c)
    proc:SetType(EFFECT_TYPE_SINGLE)
    proc:SetCode(code)
    proc:SetProperty(EFFECT_FLAG_CANNOT_DISABLE|EFFECT_FLAG_UNCOPYABLE)
    proc:SetDescription(procedure_description)
    proc:SetCondition(condition)
    proc:SetTarget(target)
    proc:SetOperation(operation)
    proc:SetValue(SUMMON_TYPE_TRIBUTE)
    c:RegisterEffect(proc)
end

local update = Effect.GlobalEffect()
update:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
update:SetCode(EVENT_ADJUST)
update:SetOperation(function()
    for c in Duel.GetMatchingGroup(Card.IsType,0,LOCATION_HAND,0,nil,TYPE_MONSTER):Iter() do
        if not registered[c] then
            registered[c] = true
            register_procedure(c,EFFECT_SUMMON_PROC,EFFECT_LIMIT_SUMMON_PROC)
            register_procedure(c,EFFECT_SET_PROC,EFFECT_LIMIT_SET_PROC)
        end
    end
end)
Duel.RegisterEffect(update,0)
