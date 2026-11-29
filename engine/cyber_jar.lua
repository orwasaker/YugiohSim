-- Cyber Jar: PoC-style sequential presentation rules for this simulator.
local s,id=GetID()
function s.initial_effect(c)
    local e=Effect.CreateEffect(c)
    e:SetDescription(aux.Stringid(id,0))
    e:SetCategory(CATEGORY_DESTROY+CATEGORY_SPECIAL_SUMMON+CATEGORY_TOHAND+CATEGORY_SEARCH+CATEGORY_SET)
    e:SetType(EFFECT_TYPE_SINGLE+EFFECT_TYPE_FLIP)
    e:SetTarget(s.target)
    e:SetOperation(s.operation)
    c:RegisterEffect(e)
end
function s.target(e,tp,eg,ep,ev,re,r,rp,chk)
    if chk==0 then return true end
    local g=Duel.GetFieldGroup(tp,LOCATION_MZONE,LOCATION_MZONE)
    Duel.SetOperationInfo(0,CATEGORY_DESTROY,g,#g,0,0)
    Duel.SetPossibleOperationInfo(0,CATEGORY_SPECIAL_SUMMON,nil,0,PLAYER_ALL,LOCATION_DECK)
end
function s.spchk(c,e,p)
    return c:IsLevelBelow(4) and c:IsCanBeSpecialSummoned(e,0,p,false,false,POS_FACEUP_ATTACK|POS_FACEDOWN_DEFENSE)
end
function s.operation(e,tp,eg,ep,ev,re,r,rp)
    local g=Duel.GetFieldGroup(tp,LOCATION_MZONE,LOCATION_MZONE)
    if Duel.Destroy(g,REASON_EFFECT)==0 then return end
    Duel.BreakEffect()
    local first=Duel.GetTurnPlayer()
    for _,p in ipairs({first,1-first}) do
        -- Capture exactly the original five in physical top-to-bottom order.
        local cards={}
        local top=Duel.GetDecktopGroup(p,5)
        for c in top:Iter() do cards[#cards+1]=c end
        table.sort(cards,function(a,b) return a:GetSequence()>b:GetSequence() end)
        local eligible=top:Filter(s.spchk,nil,e,p)
        local free=math.max(0,Duel.GetLocationCount(p,LOCATION_MZONE))
        if Duel.IsPlayerAffectedByEffect(p,CARD_BLUEEYES_SPIRIT) and #eligible>1 then eligible:Clear() end
        local chosen=eligible
        if #eligible>free then
            if free>0 then
                Duel.Hint(HINT_SELECTMSG,p,HINTMSG_SPSUMMON)
                chosen=eligible:Select(p,free,free,nil)
            else
                chosen=Group.CreateGroup()
            end
        end
        Duel.DisableShuffleCheck()
        for _,c in ipairs(cards) do
            if c:IsLocation(LOCATION_DECK) and c:IsControler(p) then
                Duel.ConfirmDecktop(p,1)
                if chosen:IsContains(c) then
                    if not Duel.SpecialSummonStep(c,0,p,p,false,false,POS_FACEUP_ATTACK|POS_FACEDOWN_DEFENSE) then
                        Duel.SendtoGrave(c,REASON_EFFECT)
                    end
                elseif eligible:IsContains(c) or not c:IsAbleToHand() then
                    Duel.SendtoGrave(c,REASON_EFFECT)
                else
                    Duel.SendtoHand(c,nil,REASON_EFFECT)
                end
            end
        end
    end
    Duel.SpecialSummonComplete()
    Duel.ShuffleHand(tp)
    Duel.ShuffleHand(1-tp)
    Duel.ShuffleSetCard(Duel.GetMatchingGroup(Card.IsFacedown,tp,LOCATION_MZONE,LOCATION_MZONE,nil))
end
