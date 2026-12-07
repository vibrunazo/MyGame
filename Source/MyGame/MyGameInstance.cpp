// Fill out your copyright notice in the Description page of Project Settings.


#include "MyGameInstance.h"
#include "Player/MyCharacter.h"
#include "AssTestProbe.h"
#include "Props/ItemDataAsset.h"
#include "Level/RoomCamera.h"
#include "Level/FloorBuilder.h"
#include "Level/RunSubsystem.h"
#include "MyGameplayTags.h"

#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"


UMyGameInstance::UMyGameInstance()
{
}

void UMyGameInstance::Init()
{
    Super::Init();
    NewGame();
}

	
void UMyGameInstance::SetCharRef(AMyCharacter* NewRef)
{
    PlayerCharRef = NewRef;
}

TArray<FString> UMyGameInstance::GetItemsICannotGetMoreOf()
{
    TArray<FString> result = TArray<FString>();
    TMap<FString, int32> ItemCount = TMap<FString, int32>();
    for (auto&& Item : Inventory)
    {
        UE_LOG(LogTemp, Warning, TEXT("inventory item: %s"), *Item->ItemName.ToString());
        int32 ThisCount = 0;
        if (ItemCount.Contains(Item->ItemName.ToString()))
        {
            ThisCount = *ItemCount.Find(Item->ItemName.ToString());
            UE_LOG(LogTemp, Warning, TEXT("already exists, have: %d of them"), ThisCount);
            ItemCount.Emplace(Item->ItemName.ToString(), ++ThisCount);
        }
        else
        {
            UE_LOG(LogTemp, Warning, TEXT("New Item, adding to count"));
            ThisCount = 1;
            ItemCount.Add(Item->ItemName.ToString(), 1);
        }
        if (ThisCount >= Item->MaxStacks && Item->MaxStacks > 0)
        {
            result.Add(Item->ItemName.ToString());
        }
    }

    return result;
}

TArray<FAssAbilityGrant> UMyGameInstance::GetPlayerAbiliies()
{
    TArray<FAssAbilityGrant> result;
    if (!PlayerCharRef) return result;
    return PlayerCharRef->Abilities;
}

void UMyGameInstance::TeleportPlayer(FVector NewLocation)
{
    if (!PlayerCharRef) return;
    PlayerCharRef->SetActorLocation(NewLocation);
}

void UMyGameInstance::DoCamShake(float Intensity)
{
    if (!CamShakeClass || !PlayerCharRef || !PlayerCharRef->CamPawnRef) return;
    FVector Loc = PlayerCharRef->CamPawnRef->GetCameraLoc();
    Loc.X += (100 - Intensity);
    ASS_TEST_PROBE(PlayerCharRef, "camera_shake", nullptr, CamShakeClass->GetPathName(), FVector::ZeroVector, Intensity);
    UGameplayStatics::PlayWorldCameraShake(GetWorld(), CamShakeClass, Loc, 0.0f, 100.f);
}

void UMyGameInstance::StartNewRun()
{
    NewGame();
    UGameplayStatics::OpenLevelBySoftObjectPtr(this, RunMap);
}

void UMyGameInstance::NextFloor()
{
    FloorNumber++;
    SeedFloor();
    UGameplayStatics::OpenLevelBySoftObjectPtr(this, RunMap);
}

void UMyGameInstance::QuitToMainMenu()
{
    UGameplayStatics::OpenLevelBySoftObjectPtr(this, MainMenuMap);
}

void UMyGameInstance::NewGame()
{
    FloorNumber = 1;
    Health = 100.f;
    Mana = 40.f;
    Inventory.Empty();
    CarriedAbilities.Empty();

    // RandomSeed when set (tests set it before StartNewRun), else -Seed=N on the command line (replaying a run for a bug
    // report), else a new one. -Floor=N starts on floor N (dev: replaying a later floor)
    int32 Seed = RandomSeed;
    if (!Seed) FParse::Value(FCommandLine::Get(), TEXT("Seed="), Seed);
    if (!Seed) Seed = FMath::Max(1, FMath::Rand());
    RunSeed = Seed;
    int32 StartFloor = 1;
    if (FParse::Value(FCommandLine::Get(), TEXT("Floor="), StartFloor)) FloorNumber = (uint8)FMath::Clamp(StartFloor, 1, 255);
    SeedFloor();
}

void UMyGameInstance::SeedFloor()
{
    RandomStream = MakeFloorStream();
    UE_LOG(LogTemp, Warning, TEXT("Run seed %d, floor %d: stream seed %d"), RunSeed, FloorNumber, RandomStream.GetInitialSeed());
}

FRandomStream UMyGameInstance::MakeFloorStream() const
{
    // floor 1 keeps the plain seed, so the seeded baselines stay valid
    FRandomStream Stream(FloorNumber <= 1 ? RunSeed : (int32)HashCombine(GetTypeHash(RunSeed), GetTypeHash((int32)FloorNumber)));
    // three draws the floor layouts were made after (the baselines depend on them)
    for (int32 Draw = 0; Draw < 3; ++Draw) Stream.RandRange(0, 10);
    return Stream;
}

int32 UMyGameInstance::TakeStartRoom()
{
    FString Room;
    if (bStartRoomTaken || !FParse::Value(FCommandLine::Get(), TEXT("Room="), Room)) return -1;
    bStartRoomTaken = true;
    if (Room.Equals(TEXT("boss"), ESearchCase::IgnoreCase)) return BossRoom;
    return Room.IsNumeric() ? FCString::Atoi(*Room) : -1;
}

void UMyGameInstance::GoToRoom(int32 Room)
{
    AFloorBuilder* Builder = URunSubsystem::GetFloorBuilder(this);
    if (!Builder || !Builder->MoveToRoom(Room)) UE_LOG(LogTemp, Warning, TEXT("GoToRoom %d: no such room, or no free spot in it"), Room);
}

void UMyGameInstance::GoToBoss()
{
    AFloorBuilder* Builder = URunSubsystem::GetFloorBuilder(this);
    if (!Builder || !Builder->MoveToRoom(Builder->FindBossRoom())) UE_LOG(LogTemp, Warning, TEXT("GoToBoss: no boss room, or no free spot in it"));
}

void UMyGameInstance::GoToFloor(int32 Floor)
{
    // as the flag does it: the player's health, mana and moves carry over
    StoreCharStats();
    FloorNumber = (uint8)(FMath::Clamp(Floor, 1, 255) - 1);
    NextFloor();
}

void UMyGameInstance::MusicBox()
{
    const int32 Count = URunSubsystem::AddFact(this, MyGameplayTags::Fact_MusicBox);
    UE_LOG(LogTemp, Display, TEXT("MusicBox: played %d time(s) on this floor"), Count);
}

void UMyGameInstance::StoreCharStats()
{
    if (PlayerCharRef)
    {
        Health = PlayerCharRef->GetAttributes()->GetHealth();
        Mana = PlayerCharRef->GetAttributes()->GetMana();
        CarriedAbilities = PlayerCharRef->Abilities;
    }
}
