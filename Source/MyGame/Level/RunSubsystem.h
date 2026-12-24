// This floor's run state. It lives and dies with the world, so nothing points into a world that travel tore down.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "GameplayTagContainer.h"
#include "RunSubsystem.generated.h"

class AFloorBuilder;

DECLARE_MULTICAST_DELEGATE_TwoParams(FFactSignature, FGameplayTag /*Fact*/, int32 /*its new count*/);

UCLASS()
class MYGAME_API URunSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	// The floor builder of this world; null outside a generated level
	UFUNCTION(BlueprintPure, Category = "Run", meta = (WorldContext = "WorldContextObject"))
	static AFloorBuilder* GetFloorBuilder(const UObject* WorldContextObject);

	void SetFloorBuilder(AFloorBuilder* Builder);

	// This floor's facts: how often something happened on it, by tag (the music box played). An enemy's pattern reads
	// them in its conditions (a tag condition owned by the World), so a fight can turn on what the player did
	UFUNCTION(BlueprintPure, Category = "Run", meta = (WorldContext = "WorldContextObject"))
	static int32 CountFact(const UObject* WorldContextObject, FGameplayTag Fact);

	// Adds to a fact's count; returns the new count
	UFUNCTION(BlueprintCallable, Category = "Run", meta = (WorldContext = "WorldContextObject"))
	static int32 AddFact(const UObject* WorldContextObject, FGameplayTag Fact, int32 Count = 1);

	// Forgets every fact, as a new floor starts with none
	UFUNCTION(BlueprintCallable, Category = "Run", meta = (WorldContext = "WorldContextObject"))
	static void ClearFacts(const UObject* WorldContextObject);

	// A fact's count changed (AddFact)
	FFactSignature OnFact;

private:
	static URunSubsystem* Get(const UObject* WorldContextObject);

	TWeakObjectPtr<AFloorBuilder> FloorBuilder;
	TMap<FGameplayTag, int32> Facts;
};
