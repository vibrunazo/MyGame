// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "MyUserWidget.h"
#include "PickupTextWidget.generated.h"

/**
 * A short text over the world that comes and goes: the item just picked up, why a door won't open
 */
UCLASS()
class MYGAME_API UPickupTextWidget : public UMyUserWidget
{
	GENERATED_BODY()
public:
	void SetTexts(const FText& Title, const FText& Text);

	UPROPERTY(BlueprintReadOnly, Category = "Pickup", meta = (BindWidget))
	class UTextBlock* ItemNameText;
	UPROPERTY(BlueprintReadOnly, Category = "Pickup", meta = (BindWidget))
	class UTextBlock* DescriptionText;

};
