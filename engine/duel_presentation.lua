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
