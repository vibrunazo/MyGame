// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "MyBlueprintFunctionLibrary.h"
#include "MyGameInstance.generated.h"

/**
 * 
 */
UCLASS()
class MYGAME_API UMyGameInstance : public UGameInstance
{
	GENERATED_BODY()

public:
	UMyGameInstance();

	void Init() override;

	// The run's flow: menu -> StartNewRun -> NextFloor after each boss -> death or quit -> menu
	UFUNCTION(BlueprintCallable, Category="MyGI")
	void StartNewRun();
	// The floor is cleared: one floor harder, same run (health, mana, items and learned moves carry over)
	UFUNCTION(BlueprintCallable, Category="MyGI")
	void NextFloor();
	UFUNCTION(BlueprintCallable, Category="MyGI")
	void QuitToMainMenu();
	// Resets the run state (floor 1, full health, no items or learned moves, a new seed)
	void NewGame();
	// Restarts the random stream for FloorNumber: floor 1 from the run seed, later floors from the seed and the floor,
	// so a seed and a floor number rebuild the same floor whatever was looted on the way
	void SeedFloor();
	// A fresh stream as SeedFloor leaves it, for planning the floor from its seed alone (AFloorBuilder::PlanTiles)
	FRandomStream MakeFloorStream() const;
	// The room -Room=N asks the first floor to start in, once per session; -1 when none, BossRoom for -Room=boss
	int32 TakeStartRoom();
	// What TakeStartRoom gives for -Room=boss: the floor's boss room, whatever its number on this seed
	static constexpr int32 BossRoom = MAX_int32;
	// Dev: moves the player into a room of this floor (console: GoToRoom 3; the room numbers are in the dev overlay)
	UFUNCTION(Exec, BlueprintCallable, Category = "MyGI|Dev")
	void GoToRoom(int32 Room);
	// Dev: moves the player into this floor's boss room (console: GoToBoss)
	UFUNCTION(Exec, BlueprintCallable, Category = "MyGI|Dev")
	void GoToBoss();
	// Dev: this run's floor N from its start, the player as it is now (console: GoToFloor 2)
	UFUNCTION(Exec, BlueprintCallable, Category = "MyGI|Dev")
	void GoToFloor(int32 Floor);
	// Dev: the music box plays once (console: MusicBox): this floor's count of it goes up by one, and the second boss
	// turns beast at three, whatever his health
	UFUNCTION(Exec, BlueprintCallable, Category = "MyGI|Dev")
	void MusicBox();
	// What carries over to the next floor, taken from the player when the floor is cleared
	void StoreCharStats();
	void SetCharRef(class AMyCharacter* NewRef);
	TArray<FString> GetItemsICannotGetMoreOf();
	TArray<FAssAbilityGrant> GetPlayerAbiliies();
	void TeleportPlayer(FVector NewLocation);
	void DoCamShake(float Intensity);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = MyGI)
	TSubclassOf<class UCameraShakeBase> CamShakeClass;

	// The generated level a run plays on, and the main menu
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = MyGI)
	TSoftObjectPtr<UWorld> RunMap;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = MyGI)
	TSoftObjectPtr<UWorld> MainMenuMap;
	// The options' volumes (UVolumeOptions): the music's sound class, every other sound's (the project's default class),
	// and the mix that holds the volumes (the project's default base mix)
	UPROPERTY(EditDefaultsOnly, Category = Volume)
	TObjectPtr<class USoundClass> MusicClass;
	UPROPERTY(EditDefaultsOnly, Category = Volume)
	TObjectPtr<class USoundClass> EffectsClass;
	UPROPERTY(EditDefaultsOnly, Category = Volume)
	TObjectPtr<class USoundMix> VolumeMix;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = MyGI)
	uint8 FloorNumber = 0;
	UPROPERTY(VisibleInstanceOnly, Category = MyGI)
	float Health = 100.f;
	UPROPERTY(VisibleInstanceOnly, Category = MyGI)
	float Mana = 100.f;
	// The player's moves, learned books included; empty until the first floor is cleared
	UPROPERTY(VisibleInstanceOnly, Category = MyGI)
	TArray<FAssAbilityGrant> CarriedAbilities;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	TArray<class UItemDataAsset*> Inventory;
	UPROPERTY(VisibleDefaultsOnly, BlueprintReadWrite)
	class AMyCharacter* PlayerCharRef;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = MyGI)
	int32 RandomSeed = 0;
	// The run's seed: -Seed=N replays it
	UPROPERTY(VisibleInstanceOnly, Category = MyGI)
	int32 RunSeed = 0;
	UPROPERTY(VisibleInstanceOnly, Category = MyGI)
	FRandomStream RandomStream;
	bool bStartRoomTaken = false;
};
