#pragma once

#include "CoreMinimal.h"
#include "ActiveGameplayEffectHandle.h"
#include "Blueprint/UserWidget.h"
#include "DurationBarWidget.generated.h"

/**
 * How long an effect on a character still lasts, under its health bar (WBP_DurationBar); UMyHealthBar adds and removes it.
 * An animation only goes on while its widget is drawn, so the bar puts its own where the effect is each time it is: the
 * time off the screen counts too (issue #34).
 */
UCLASS()
class MYGAME_API UDurationBarWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	void SetEffect(const class UAbilitySystemComponent* AbilitySystem, const struct FActiveGameplayEffect& Effect, const class UMyGameplayEffectUIData& UIData);

protected:
	void NativeConstruct() override;
	void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	UPROPERTY(BlueprintReadOnly, Category = "Effect", meta = (BindWidget))
	TObjectPtr<class UImage> BuffIcon;
	// The bar as the effect goes by, whatever its length here
	UPROPERTY(Transient, meta = (BindWidgetAnim))
	TObjectPtr<class UWidgetAnimation> BarDrain;
	// The icon, again and again
	UPROPERTY(Transient, meta = (BindWidgetAnim))
	TObjectPtr<UWidgetAnimation> IconIni;

private:
	TWeakObjectPtr<const UAbilitySystemComponent> Owner;
	FActiveGameplayEffectHandle Handle;
};
