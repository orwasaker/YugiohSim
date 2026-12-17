-- Call of Darkness
-- Local compatibility override: do not yield from EVENT_ADJUST.
local s,id=GetID()
function s.initial_effect(c)
    local e1=Effect.CreateEffect(c)
    e1:SetType(EFFECT_TYPE_ACTIVATE)
    e1:SetCode(EVENT_FREE_CHAIN)
    e1:SetOperation(s.activate)
    c:RegisterEffect(e1)
    -- Handle subsequent Monster Reborn summons through their specific event.
    local e2=Effect.CreateEffect(c)
    e2:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
    e2:SetProperty(EFFECT_FLAG_IGNORE_IMMUNE)
    e2:SetCode(EVENT_SPSUMMON_SUCCESS)
    e2:SetRange(LOCATION_SZONE)
    e2:SetOperation(s.summonop)
    c:RegisterEffect(e2)
    -- Preserve the original opponent-only setting/activation restrictions.
    local e3=Effect.CreateEffect(c)
    e3:SetType(EFFECT_TYPE_FIELD)
    e3:SetRange(LOCATION_SZONE)
    e3:SetCode(EFFECT_CANNOT_SSET)
    e3:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
    e3:SetTargetRange(0,1)
    e3:SetTarget(function(_,c)return c:IsCode(CARD_MONSTER_REBORN)end)
    c:RegisterEffect(e3)
    local e4=Effect.CreateEffect(c)
    e4:SetType(EFFECT_TYPE_FIELD)
    e4:SetRange(LOCATION_SZONE)
    e4:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
    e4:SetCode(EFFECT_CANNOT_ACTIVATE)
    e4:SetTargetRange(0,1)
    e4:SetValue(function(_,re)return re:GetHandler():IsCode(CARD_MONSTER_REBORN)end)
    c:RegisterEffect(e4)
end
s.listed_names={CARD_MONSTER_REBORN}
function s.reborn(c)
    return c:IsLocation(LOCATION_MZONE)
        and c:IsSummonType(SUMMON_TYPE_SPECIAL+SUMMON_WITH_MONSTER_REBORN)
end
function s.activate(e,tp,eg,ep,ev,re,r,rp)
    -- Sweep both fields once when the continuous trap resolves.
    if not e:GetHandler():IsRelateToEffect(e) then return end
    local g=Duel.GetMatchingGroup(s.reborn,tp,LOCATION_MZONE,LOCATION_MZONE,nil)
    if #g>0 then
        Duel.SendtoGrave(g,REASON_EFFECT)
    end
end
function s.summonop(e,tp,eg,ep,ev,re,r,rp)
    -- Restrict processing to the actual successful summon event.
    local g=eg:Filter(s.reborn,nil)
    if #g>0 then
        Duel.SendtoGrave(g,REASON_EFFECT)
    end
end
