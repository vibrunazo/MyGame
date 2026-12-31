// Fill out your copyright notice in the Description page of Project Settings.


#include "MyHealthBar.h"
#include "DurationBarWidget.h"

#include "Components/VerticalBox.h"
#include "GameplayEffect.h"

void UMyHealthBar::GetRatioFromHealth(float NewHealth)
{

}

float UMyHealthBar::GetHealth()
{
    return Health;
}

void UMyHealthBar::AddDuration(const UAbilitySystemComponent* AbilitySystem, const FActiveGameplayEffect& Effect)
{
    const UMyGameplayEffectUIData* UIData = Effect.Spec.Def->FindComponent<UMyGameplayEffectUIData>();
    if (!UIData || !DurationBar || Durations.Contains(Effect.Handle)) return;
    UDurationBarWidget* Bar = CreateWidget<UDurationBarWidget>(this, DurationBar);
    Bar->SetEffect(AbilitySystem, Effect, *UIData);
    PanelOfDurations->AddChildToVerticalBox(Bar);
    Durations.Add(Effect.Handle, Bar);
}

void UMyHealthBar::RemoveDuration(FActiveGameplayEffectHandle Handle)
{
    TObjectPtr<UDurationBarWidget> Bar;
    if (Durations.RemoveAndCopyValue(Handle, Bar) && Bar) Bar->RemoveFromParent();
}
