// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "TileTemplate.h"
#include "GameFramework/Actor.h"
#include "Door.generated.h"

UCLASS()
class MYGAME_API ADoor : public AActor
{
	GENERATED_BODY()
	
public:	
	// Sets default values for this actor's properties
	ADoor();

	UFUNCTION(BlueprintCallable, Category = Door)
	void OpenDoor();
	UFUNCTION(BlueprintImplementableEvent, Category = Door)
	void OnOpenDoorBP();
	UFUNCTION(BlueprintCallable, Category = Door)
	void CloseDoor();
	UFUNCTION(BlueprintImplementableEvent, Category = Door)
	void OnCloseDoorBP();
	void SetSymbol(ETileType SymbolType);
	// A locked door stays shut whatever the rooms do, with a padlock on it, until it's unlocked: the boss's door, until
	// the player has the key (AFloorBuilder::LockBossRoom)
	void Lock();
	void Unlock();
	UFUNCTION()
	void OnLockedTrigger(UPrimitiveComponent* Overlapped, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex, bool bFromSweep, const FHitResult& Sweep);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class USceneComponent* MyRoot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UBoxComponent* BoxCollision;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UStaticMeshComponent* DoorMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UStaticMeshComponent* DoorFrame;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UStaticMeshComponent* SymbolMeshA;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UStaticMeshComponent* SymbolMeshB;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UPointLightComponent* LightA;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UPointLightComponent* LightB;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Door)
	class UStaticMesh *TreasureMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Door)
	class UNiagaraSystem* TreasureParticles;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Door)
	class UStaticMesh *BossMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Door)
	class UNiagaraSystem* BossParticles;
	// Shown while it's locked, through the middle of the door
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UStaticMeshComponent* LockMesh;
	// A player who comes this close to it while it's locked is told where the key is
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Door)
	class UBoxComponent* LockedTrigger;
	UPROPERTY(EditDefaultsOnly, Category = Door)
	TSubclassOf<class AWidgetActor> LockedTextActor;
	UPROPERTY(EditDefaultsOnly, Category = Door)
	FText LockedTitle = NSLOCTEXT("Door", "LockedTitle", "Locked");
	UPROPERTY(EditDefaultsOnly, Category = Door)
	FText LockedText = NSLOCTEXT("Door", "LockedText", "The key is in the treasure room");
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = Door)
	bool bIsLocked = false;

	bool bIsDoorOpen = false;
private:
	// Opens or shuts it: open when the rooms want it open and it isn't locked
	void Update();
	bool bWantsOpen = false;
	double LastTextTime = -100.0;

protected:
	// Called when the game starts or when spawned
	virtual void BeginPlay() override;

public:	
	// Called every frame
	virtual void Tick(float DeltaTime) override;

};
