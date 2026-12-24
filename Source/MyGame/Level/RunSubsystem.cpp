#include "RunSubsystem.h"
#include "FloorBuilder.h"
#include "Engine/World.h"

URunSubsystem* URunSubsystem::Get(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	return World ? World->GetSubsystem<URunSubsystem>() : nullptr;
}

void URunSubsystem::SetFloorBuilder(AFloorBuilder* Builder)
{
	FloorBuilder = Builder;
}

AFloorBuilder* URunSubsystem::GetFloorBuilder(const UObject* WorldContextObject)
{
	const URunSubsystem* Run = Get(WorldContextObject);
	return Run ? Run->FloorBuilder.Get() : nullptr;
}

int32 URunSubsystem::CountFact(const UObject* WorldContextObject, FGameplayTag Fact)
{
	const URunSubsystem* Run = Get(WorldContextObject);
	return Run ? Run->Facts.FindRef(Fact) : 0;
}

int32 URunSubsystem::AddFact(const UObject* WorldContextObject, FGameplayTag Fact, int32 Count)
{
	URunSubsystem* Run = Get(WorldContextObject);
	if (!Run || !Fact.IsValid()) return 0;
	int32& Now = Run->Facts.FindOrAdd(Fact);
	Now = FMath::Max(0, Now + Count);
	const int32 Result = Now;  // a listener may add a fact of its own, which can move the map's entries
	Run->OnFact.Broadcast(Fact, Result);
	return Result;
}

void URunSubsystem::ClearFacts(const UObject* WorldContextObject)
{
	if (URunSubsystem* Run = Get(WorldContextObject)) Run->Facts.Reset();
}
