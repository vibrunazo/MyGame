// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "../Abilities/MyGameplayEffectUIData.h"

#include "GameplayEffect.h"
#include "Blueprint/UserWidget.h"
#include "MyHealthBar.generated.h"

/**
 * 
 */
UCLASS()
class MYGAME_API UMyHealthBar : public UUserWidget
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintImplementableEvent)
	void SetHealth(float NewHealth);
	UFUNCTION(BlueprintImplementableEvent)
	void SetMaxHealth(float NewMaxHealth);
	UFUNCTION(BlueprintCallable)
	void GetRatioFromHealth(float Health);
	UFUNCTION(BlueprintCallable)
	float GetHealth();
	/** A bar for how long an effect still lasts, until RemoveDuration; none for an effect with no UI data. */
	void AddDuration(const class UAbilitySystemComponent* AbilitySystem, const FActiveGameplayEffect& Effect);
	void RemoveDuration(FActiveGameplayEffectHandle Handle);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category ="HealthBar")
	float Health;

	UPROPERTY(EditDefaultsOnly, Category = "HealthBar")
	TSubclassOf<class UDurationBarWidget> DurationBar;

protected:
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<class UVerticalBox> PanelOfDurations;

private:
	UPROPERTY(BlueprintReadOnly, Category = "HealthBar", meta = (AllowPrivateAccess))
	TMap<FActiveGameplayEffectHandle, TObjectPtr<UDurationBarWidget>> Durations;
};
