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

	// A boss tile: the enemies that stand among the regular ones on the floors that end in this boss (his moves, one
	// each, so the player has met them before he uses them). They take the places of some of each fight tile's enemies
	UPROPERTY(BlueprintReadOnly, EditAnywhere, meta = (EditCondition = "TileType == ETileType::Boss"))
	TArray<TSoftClassPtr<class AEnemyCharBase>> FloorEnemies;

	// How many of a fight tile's enemies they replace: this share of them, rounded up (so at least one in every tile)
	UPROPERTY(BlueprintReadOnly, EditAnywhere, meta = (ClampMin = "0", ClampMax = "1", EditCondition = "TileType == ETileType::Boss"))
	float FloorEnemyShare = 0.33f;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	bool bIsWalled = false;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	bool bIsDoored = false;
	UPROPERTY(BlueprintReadOnly, EditAnywhere)
	FVector RoomSize = FVector(2000.f, 2000.f, 1000.f);
	
};
