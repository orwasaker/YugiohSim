-- All Encompassing Ritual
local s,id=GetID()
function s.initial_effect(c)
    Ritual.AddProcGreater{handler=c,filter=Card.IsRitualMonster,
        location=LOCATION_HAND,extrafil=s.extrafil,matfilter=s.matfilter,
        extraop=s.materialop}
    -- Search directly from the Deck.
    local e1=Effect.CreateEffect(c)
    e1:SetDescription(aux.Stringid(id,0))
    e1:SetCategory(CATEGORY_TOHAND+CATEGORY_SEARCH)
    e1:SetType(EFFECT_TYPE_IGNITION)
    e1:SetRange(LOCATION_DECK)
    e1:SetCost(s.deckcost)
    e1:SetTarget(s.thtg)
    e1:SetOperation(s.thop)
    c:RegisterEffect(e1)
    -- Recover from the GY.
    local e2=e1:Clone()
    e2:SetDescription(aux.Stringid(id,1))
    e2:SetCategory(CATEGORY_TOHAND)
    e2:SetRange(LOCATION_GRAVE)
    e2:SetCost(s.gycost)
    c:RegisterEffect(e2)
end
function s.matfilter(c,e,tp)
    if not c:IsMonster() or not c:HasLevel() or not c:IsControler(tp) then return false end
    if c:IsLocation(LOCATION_GRAVE) then
        return c:IsAbleToRemove() and not c:IsHasEffect(EFFECT_NECRO_VALLEY)
    end
    return c:IsLocation(LOCATION_HAND+LOCATION_MZONE) and c:IsAbleToGrave()
end
function s.extrafil(e,tp)
    return Duel.GetMatchingGroup(s.matfilter,tp,LOCATION_GRAVE,0,nil,e,tp)
end
function s.materialop(mat,e,tp,eg,ep,ev,re,r,rp,tc)
    local gy=mat:Filter(Card.IsLocation,nil,LOCATION_GRAVE)
    local other=mat-gy
    if #other>0 then Duel.SendtoGrave(other,REASON_EFFECT+REASON_MATERIAL+REASON_RITUAL) end
    if #gy>0 then Duel.Remove(gy,POS_FACEUP,REASON_EFFECT+REASON_MATERIAL+REASON_RITUAL) end
end
function s.deckcost(e,tp,eg,ep,ev,re,r,rp,chk)
    if chk==0 then return Duel.IsExistingMatchingCard(Card.IsAbleToRemoveAsCost,tp,LOCATION_HAND,0,1,nil) end
    Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_REMOVE)
    local g=Duel.SelectMatchingCard(tp,Card.IsAbleToRemoveAsCost,tp,LOCATION_HAND,0,1,1,nil)
    Duel.Remove(g,POS_FACEUP,REASON_COST)
end
function s.gycost(e,tp,eg,ep,ev,re,r,rp,chk)
    local c=e:GetHandler()
    if chk==0 then return Duel.IsExistingMatchingCard(Card.IsAbleToRemoveAsCost,tp,LOCATION_GRAVE,0,2,c) end
    Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_REMOVE)
    local g=Duel.SelectMatchingCard(tp,Card.IsAbleToRemoveAsCost,tp,LOCATION_GRAVE,0,2,2,c)
    Duel.Remove(g,POS_FACEUP,REASON_COST)
end
function s.thtg(e,tp,eg,ep,ev,re,r,rp,chk)
    local c=e:GetHandler()
    if chk==0 then return c:IsAbleToHand() end
    Duel.SetOperationInfo(0,CATEGORY_TOHAND,c,1,tp,c:GetLocation())
end
function s.thop(e,tp,eg,ep,ev,re,r,rp)
    local c=e:GetHandler()
    if c:IsRelateToEffect(e) and Duel.SendtoHand(c,nil,REASON_EFFECT)>0 then
        Duel.ConfirmCards(1-tp,c)
    end
end
