// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "TileTemplate.generated.h"


UENUM(BlueprintType)
enum class ETileType : uint8
{
	Empty 		UMETA(DisplayName="Empty"),
	Enemies 	UMETA(DisplayName="Enemies"),
	Boss		UMETA(DisplayName="Boss"),
	Treasure
};

/**
 * 
 */
UCLASS()
class MYGAME_API UTileTemplate : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	// The room's map, streamed in as a level instance at the room's grid cell
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	TSoftObjectPtr<UWorld> Level;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	ETileType TileType = ETileType::Empty;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	int32 Difficulty = 0;
	// A boss tile: which of the run's bosses it holds, from 1. The floors take the bosses in turn by this number (the
	// first floor the lowest, the next floor the next, round again after the highest), so a new boss joins by its number
	UPROPERTY(BlueprintReadOnly, EditAnywhere, meta = (ClampMin = "1", EditCondition = "TileType == ETileType::Boss"))
	int32 BossNumber = 1;

	// An enemies tile that introduces a boss: that boss's number (0: an ordinary tile). It's never picked at random: on
	// the first floor that ends in that boss, these tiles take the walk's last places before its room
	UPROPERTY(BlueprintReadOnly, EditAnywhere, meta = (ClampMin = "0", EditCondition = "TileType == ETileType::Enemies"))
	int32 IntroducesBoss = 0;

	// Which of a boss's introductions comes first: the lowest, the highest right before the boss
	UPROPERTY(BlueprintReadOnly, EditAnywhere, meta = (EditCondition = "IntroducesBoss > 0"))
	int32 IntroOrder = 0;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	bool bIsWalled = false;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	bool bIsDoored = false;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	FVector RoomSize = FVector(2000.f, 2000.f, 1000.f);
	
};
