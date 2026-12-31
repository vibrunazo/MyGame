#include "DurationBarWidget.h"
#include "../Abilities/MyGameplayEffectUIData.h"
#include "AbilitySystemComponent.h"
#include "Animation/WidgetAnimation.h"
#include "Components/Image.h"
#include "Engine/World.h"

void UDurationBarWidget::SetEffect(const UAbilitySystemComponent* AbilitySystem, const FActiveGameplayEffect& Effect, const UMyGameplayEffectUIData& UIData)
{
	Owner = AbilitySystem;
	Handle = Effect.Handle;
	const FBuffUI Look = UIData.GetBuffUI();
	BuffIcon->SetBrush(Look.Icon);
	BuffIcon->SetColorAndOpacity(Look.Color);
}

void UDurationBarWidget::NativeConstruct()
{
	Super::NativeConstruct();
	PlayAnimation(IconIni, 0.f, 0);
}

void UDurationBarWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	const FActiveGameplayEffect* Effect = Owner.IsValid() ? Owner->GetActiveGameplayEffect(Handle) : nullptr;
	if (!Effect) return;
	const float Gone = 1.f - Effect->GetTimeRemaining(GetWorld()->GetTimeSeconds()) / Effect->GetDuration();
	const float Time = FMath::Clamp(Gone, 0.f, 1.f) * BarDrain->GetEndTime();
	if (!IsAnimationPlaying(BarDrain)) PlayAnimation(BarDrain, Time, 1, EUMGSequencePlayMode::Forward, BarDrain->GetEndTime() / Effect->GetDuration());
	SetAnimationCurrentTime(BarDrain, Time);
}
