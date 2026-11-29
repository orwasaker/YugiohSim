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
