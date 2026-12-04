-- Report the core's pending damage before either player answers a damage-calculation prompt.
local damage_preview = Effect.GlobalEffect()
damage_preview:SetType(EFFECT_TYPE_FIELD | EFFECT_TYPE_CONTINUOUS)
damage_preview:SetCode(EVENT_PRE_DAMAGE_CALCULATE)
damage_preview:SetOperation(function()
    for player = 0, 1 do
        local amount = Duel.GetBattleDamage(player)
        if amount > 0 then Duel.Hint(HINT_MESSAGE, player, 0x5953440000000000 | amount) end
    end
end)
Duel.RegisterEffect(damage_preview, 0)

-- This event identifies the losing combatant even if both cards have the same controller.
local battle_damage = Effect.GlobalEffect()
battle_damage:SetType(EFFECT_TYPE_FIELD | EFFECT_TYPE_CONTINUOUS)
battle_damage:SetCode(EVENT_PRE_BATTLE_DAMAGE)
battle_damage:SetOperation(function(_, _, sources, player)
    local attacker, defender = Duel.GetAttacker(), Duel.GetAttackTarget()
    local role = 0
    if attacker and defender and attacker:IsControler(player) and defender:IsControler(player) then
        role = sources and sources:IsContains(attacker) and 2 or 1
    elseif attacker and attacker:IsControler(player) then
        role = 1
    elseif defender and defender:IsControler(player) then
        role = 2
    end
    Duel.Hint(HINT_MESSAGE, player, 0x5953450000000000 | role)
end)
Duel.RegisterEffect(battle_damage, 0)


-- Report active external stat effects, rather than inferring them from net stats.
-- Each adjust publishes a complete replacement set of public relationship edges.
local function relationship_location(c)
    if not c or not c:IsFaceup() or not c:IsLocation(LOCATION_ONFIELD) then return nil end
    local loc=c:GetLocation()
    if loc==LOCATION_FZONE then loc=LOCATION_SZONE end
    if loc~=LOCATION_MZONE and loc~=LOCATION_SZONE then return nil end
    return c:GetControler()*256+loc*16+c:GetSequence()
end
local stat_relationships=Effect.GlobalEffect()
stat_relationships:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
stat_relationships:SetCode(EVENT_ADJUST)
stat_relationships:SetOperation(function()
    Duel.Hint(HINT_MESSAGE,0,0x5953460000000000)
    local seen={}
    local monsters=Duel.GetMatchingGroup(Card.IsFaceup,0,LOCATION_MZONE,LOCATION_MZONE,nil)
    for monster in aux.Next(monsters) do
        for _,code in ipairs({EFFECT_UPDATE_ATTACK,EFFECT_UPDATE_DEFENSE,EFFECT_SET_ATTACK,EFFECT_SET_DEFENSE,
                EFFECT_SET_ATTACK_FINAL,EFFECT_SET_DEFENSE_FINAL,EFFECT_SET_BASE_ATTACK,EFFECT_SET_BASE_DEFENSE}) do
            for _,e in ipairs({monster:IsHasEffect(code)}) do
                local source=e:GetHandler()
                local a,b=relationship_location(source),relationship_location(monster)
                if a and b and a~=b and not source:IsType(TYPE_EQUIP) then
                    local value=e:GetValue()
                    if (code==EFFECT_UPDATE_ATTACK or code==EFFECT_UPDATE_DEFENSE) and type(value)=="function" then
                        local ok,result=pcall(value,e,monster)
                        value=ok and result or nil
                    end
                    if (code~=EFFECT_UPDATE_ATTACK and code~=EFFECT_UPDATE_DEFENSE) or
                            (type(value)=="number" and value~=0) then
                        local kind=source:IsType(TYPE_FIELD) and 1 or 2
                        local edge=kind*0x1000000+a*4096+b
                        if not seen[edge] then
                            seen[edge]=true
                            Duel.Hint(HINT_MESSAGE,0,0x5953470000000000|edge)
                        end
                    end
                end
            end
        end
    end
end)
Duel.RegisterEffect(stat_relationships,0)

-- AI observation telemetry: public, face-up cards only. No decisions or
-- modifications to the duel. Capability flags distinguish a persistent
-- restriction from phase/attack-count legality, which the core offers separately.
local ai_caps=Effect.GlobalEffect()
ai_caps:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
ai_caps:SetCode(EVENT_ADJUST)
ai_caps:SetOperation(function()
    Duel.Hint(HINT_MESSAGE,0,0x5953480000000000)
    -- Report externally granted tribute permission without exposing card
    -- identity, including when the publicly selected target is face-down.
    for p=0,1 do
        local group=Duel.GetFieldGroup(p,0,LOCATION_MZONE)
        for c in aux.Next(group) do
            for _,e in ipairs({c:IsHasEffect(EFFECT_EXTRA_RELEASE)}) do
                local owner=e:GetOwner()
                if owner and owner:GetControler()==p then
                    Duel.Hint(HINT_MESSAGE,0,0x59534c0000000000|(p<<8)|c:GetSequence())
                    break
                end
            end
        end
    end
    -- Track disabled public floodgates as well. A disabled continuous
    -- Trap must not be mistaken for an active restriction.
    local gates=Duel.GetMatchingGroup(Card.IsFaceup,0,LOCATION_SZONE,LOCATION_SZONE,nil)
    for c in aux.Next(gates) do
        local code=c:GetCode()
        if (code==61740673 or code==511002996 or code==51452091 or code==58921041 or code==82732705) and c:IsDisabled() then
            local loc=c:GetControler()*16+c:GetSequence()
            Duel.Hint(HINT_MESSAGE,0,0x59534f0000000000|loc)
        end
    end
    local monsters=Duel.GetMatchingGroup(Card.IsFaceup,0,LOCATION_MZONE,LOCATION_MZONE,nil)
    for c in aux.Next(monsters) do
        local flags=0
        if c:IsHasEffect(EFFECT_CANNOT_ATTACK) then flags=flags|1 end
        if c:IsHasEffect(EFFECT_CANNOT_CHANGE_POSITION) then flags=flags|2 end
        if c:IsDisabled() then flags=flags|4 end
        if c:IsHasEffect(EFFECT_CANNOT_DIRECT_ATTACK) then flags=flags|8 end
        if c:IsHasEffect(EFFECT_CANNOT_BE_BATTLE_TARGET) then flags=flags|16 end
        if c:IsHasEffect(EFFECT_CANNOT_BE_EFFECT_TARGET) then flags=flags|32 end
        if c:IsHasEffect(EFFECT_INDESTRUCTABLE_EFFECT) then flags=flags|64 end
        if c:IsHasEffect(EFFECT_INDESTRUCTABLE_BATTLE) then flags=flags|128 end
        -- Reset metadata is not exposed by every core build. Only flag confirmed phase resets.
        if c:GetOwner()~=c:GetControler() then
            for _,e in ipairs({c:IsHasEffect(EFFECT_SET_CONTROL)}) do
                if type(e.GetReset)=="function" then
                    local ok,reset=pcall(e.GetReset,e)
                    if ok and type(reset)=="number" and (reset & RESET_PHASE)~=0 then flags=flags|256 end
                end
            end
        end
        local loc=c:GetControler()*16+c:GetSequence()
        -- Report the effective original/base values separately from current
        -- ATK/DEF. Base changes must not use the ordinary modifier animation.
        Duel.Hint(HINT_MESSAGE,0,0x59534e0000000000|(loc<<32)|(math.max(0,math.min(65535,c:GetBaseAttack()))<<16)|math.max(0,math.min(65535,c:GetBaseDefense())))
        -- Capture actual stats at adjustment time, not the eventual snapshot.
        Duel.Hint(HINT_MESSAGE,0,0x59534d0000000000|(loc<<32)|(math.max(0,math.min(65535,c:GetAttack()))<<16)|math.max(0,math.min(65535,c:GetDefense())))
        Duel.Hint(HINT_MESSAGE,0,0x5953490000000000|(loc<<16)|flags)
        -- Evaluate each actual opposing face-up combatant separately. A value
        -- callback can be conditional on the attacker or defender.
        local opponents=Duel.GetMatchingGroup(Card.IsFaceup,c:GetControler(),0,LOCATION_MZONE,nil)
        for other in aux.Next(opponents) do
            local protected=false
            for _,e in ipairs({c:IsHasEffect(EFFECT_INDESTRUCTABLE_BATTLE)}) do
                local value=e:GetValue()
                if type(value)=="function" then
                    local ok,result=pcall(value,e,other)
                    if ok and (result==true or type(result)=="number" and result~=0) then protected=true end
                elseif value==true or type(value)=="number" and value~=0 then
                    protected=true
                end
            end
            if protected then
                local target=other:GetControler()*16+other:GetSequence()
                Duel.Hint(HINT_MESSAGE,0,0x59534a0000000000|(loc<<8)|target)
            end
        end
        -- Report only public equip sources of persistent attack restrictions.
        for _,e in ipairs({c:IsHasEffect(EFFECT_CANNOT_ATTACK)}) do
            local source=e:GetHandler()
            if source and source:IsFaceup() and source:IsLocation(LOCATION_SZONE) then
                local source_loc=source:GetControler()*16+source:GetSequence()
                Duel.Hint(HINT_MESSAGE,0,0x59534b0000000000|(loc<<8)|source_loc)
            end
        end
    end
end)
Duel.RegisterEffect(ai_caps,0)
