// Fill out your copyright notice in the Description page of Project Settings.


#include "MyAIController.h"
#include "MyCharacter.h"
#include "MyPatternAsset.h"
#include "MyPatternDriver.h"
#include "MyPatternStepper.h"
#include "AssMoverComponent.h"
#include "../MyGameplayTags.h"
#include "AssAbilitySystemComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "NavigationSystem.h"
#include "NavigationData.h"

#include "Navigation/CrowdFollowingComponent.h"
#include "Perception/AIPerceptionComponent.h"
#include "Perception/AISenseConfig_Sight.h"
#include "AbilitySystemComponent.h"
#include "AbilitySystemGlobals.h"

AMyAIController::AMyAIController(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UCrowdFollowingComponent>(TEXT("PathFollowingComponent")))
{
	// The values every enemy's old PawnSensing used: 700 units, 90 degrees to each side, players only (filtered below)
	SightConfig = CreateDefaultSubobject<UAISenseConfig_Sight>(TEXT("SightConfig"));
	SightConfig->SightRadius = 700.f;
	SightConfig->LoseSightRadius = 800.f;
	SightConfig->PeripheralVisionAngleDegrees = 90.f;
	SightConfig->DetectionByAffiliation.bDetectEnemies = true;
	SightConfig->DetectionByAffiliation.bDetectNeutrals = true;
	SightConfig->DetectionByAffiliation.bDetectFriendlies = true;

	UAIPerceptionComponent* Perception = CreateDefaultSubobject<UAIPerceptionComponent>(TEXT("AIPerception"));
	Perception->ConfigureSense(*SightConfig);
	Perception->SetDominantSense(SightConfig->GetSenseImplementation());
	SetPerceptionComponent(*Perception);

	PatternDriver = CreateDefaultSubobject<UMyPatternDriver>(TEXT("PatternDriver"));
	PatternMover = CreateDefaultSubobject<UAssMoverComponent>(TEXT("PatternMover"));
	PatternMover->bChaseArrives = false;
	PatternMover->bFailWhenPinned = false;
	PatternMover->bAcceptPartialPaths = true;
}

ACharacter* AMyAIController::GetPatternTarget() const
{
	return PatternDriver ? PatternDriver->GetPatternTarget() : nullptr;
}

void AMyAIController::SetPatternTarget(AActor* Target)
{
	ACharacter* AsCharacter = Cast<ACharacter>(Target);
	if (PatternDriver) PatternDriver->SetTarget(AsCharacter);
	AMyPatternStepper::FollowTarget(GetWorld(), AsCharacter);
}

void AMyAIController::StepPattern()
{
	if (!UsesPattern() || !PatternDriver || bPatternFrozen) return;
	EnsurePatternStarted();
	PatternDriver->TickPattern();
	WalkDown();
}

FPathFollowingRequestResult AMyAIController::MoveTo(const FAIMoveRequest& MoveRequest, FNavPathSharedPtr* OutPath)
{
	// On its way off a ledge, the move goes on: whoever asked asks again once it has landed
	FPathFollowingRequestResult GettingDown;
	GettingDown.Code = EPathFollowingRequestResult::RequestSuccessful;
	GettingDown.MoveId = GetCurrentMoveRequestID();
	if (!WayDown.IsZero()) return GettingDown;

	FNavPathSharedPtr Path;
	const FPathFollowingRequestResult Result = Super::MoveTo(MoveRequest, &Path);
	if (OutPath) *OutPath = Path;
	const bool bFullPath = Result.Code == EPathFollowingRequestResult::AlreadyAtGoal || (Path.IsValid() && !Path->IsPartial());
	if (bFullPath || !UsesPattern() || !MoveRequest.IsUsingPathfinding()) return Result;

	const AActor* GoalActor = MoveRequest.GetGoalActor();
	FVector Direction;
	if (!FindWayDown(GoalActor ? GoalActor->GetActorLocation() : MoveRequest.GetGoalLocation(), Direction)) return Result;
	// Not by path following: the crowd keeps its agents on the mesh, and turns them back at the edge
	constexpr double GiveUpSeconds = 4.0;
	StopMovement();
	WayDown = Direction;
	WayDownUntil = GetWorld()->GetTimeSeconds() + GiveUpSeconds;
	bLeftLedge = false;
	GettingDown.MoveId = GetCurrentMoveRequestID();
	return GettingDown;
}

bool AMyAIController::FindWayDown(const FVector& Goal, FVector& OutDirection) const
{
	constexpr float Reach = 500.f, Step = 50.f, Drop = 2000.f;
	constexpr int32 Directions = 16;
	const ACharacter* Me = GetPawn<ACharacter>();
	const UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
	const ANavigationData* NavData = Nav && Me ? Nav->GetNavDataForProps(Me->GetNavAgentPropertiesRef(), Me->GetActorLocation()) : nullptr;
	if (!NavData || !Me->GetCharacterMovement()->IsMovingOnGround()) return false;

	const UCapsuleComponent* Capsule = Me->GetCapsuleComponent();
	const float StepUp = Me->GetCharacterMovement()->MaxStepHeight;
	const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
	const FVector At = Me->GetActorLocation();
	const float Feet = At.Z - HalfHeight;
	// The body without the height it steps over
	const FCollisionShape Body = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius() * 0.9f, HalfHeight - StepUp * 0.5f);
	const FVector Raised(0.f, 0.f, StepUp * 0.5f);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(WayDown), false, Me);
	const FCollisionObjectQueryParams Floors(ECC_WorldStatic);
	const FVector ToGoal = (Goal - At).GetSafeNormal2D();
	const FVector First = ToGoal.IsNearlyZero() ? Me->GetActorForwardVector().GetSafeNormal2D() : ToGoal;
	for (float Out = Step; Out <= Reach; Out += Step)
	{
		for (int32 Index = 0; Index < Directions; ++Index)
		{
			// The goal's way first, then the ways beside it, left and right in turn
			const float Turn = (Index % 2 ? 1.f : -1.f) * ((Index + 1) / 2) * 360.f / Directions;
			const FVector Way = First.RotateAngleAxis(Turn, FVector::UpVector);
			const FVector Over = At + Way * Out;
			FHitResult Floor;
			if (!GetWorld()->LineTraceSingleByObjectType(Floor, Over, Over - FVector(0.f, 0.f, Drop), Floors, Params)) continue;
			if (Floor.ImpactPoint.Z > Feet - StepUp || Floor.ImpactNormal.Z < Me->GetCharacterMovement()->GetWalkableFloorZ()) continue;
			if (GetWorld()->SweepTestByObjectType(At + Raised, Over + Raised, FQuat::Identity, Floors, Body, Params)) continue;
			FPathFindingQuery Query(*Me, *NavData, Floor.ImpactPoint, Goal);
			Query.SetAllowPartialPaths(false);
			if (!Nav->TestPathSync(Query)) continue;
			OutDirection = Way;
			return true;
		}
	}
	return false;
}

void AMyAIController::WalkDown()
{
	if (WayDown.IsZero()) return;
	AMyCharacter* Me = GetPawn<AMyCharacter>();
	const bool bFalling = Me && Me->GetCharacterMovement()->IsFalling();
	bLeftLedge |= bFalling;
	if (!Me || (bLeftLedge && !bFalling) || GetWorld()->GetTimeSeconds() > WayDownUntil)
	{
		WayDown = FVector::ZeroVector;
		return;
	}
	if (!bFalling && Me->HasMoveControl()) Me->AddMovementInput(WayDown);
}

void AMyAIController::BeginPlay()
{
	Super::BeginPlay();
	if (UAIPerceptionComponent* Perception = GetAIPerceptionComponent())
	{
		Perception->OnTargetPerceptionUpdated.AddDynamic(this, &AMyAIController::OnTargetPerceived);
	}
}

void AMyAIController::OnTargetPerceived(AActor* Actor, FAIStimulus Stimulus)
{
	APawn* SeenPawn = Cast<APawn>(Actor);
	if (!Stimulus.WasSuccessfullySensed() || !SeenPawn || !SeenPawn->IsPlayerControlled()) return;
	if (AMyCharacter* Me = GetPawn<AMyCharacter>()) Me->OnPawnSeen(SeenPawn);
}

void AMyAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	RespondedEvents.Reset();
	for (const FAIEventResponse& Response : EventResponses) RespondedEvents.AddTag(Response.Event);
	PawnAbilitySystem = UAbilitySystemGlobals::GetAbilitySystemComponentFromActor(InPawn);
	if (PawnAbilitySystem.IsValid() && !RespondedEvents.IsEmpty())
	{
		PawnEventHandle = PawnAbilitySystem->AddGameplayEventTagContainerDelegate(RespondedEvents,
			FGameplayEventTagMulticastDelegate::FDelegate::CreateUObject(this, &AMyAIController::OnPawnGameplayEvent));
	}
	if (PawnAbilitySystem.IsValid())
	{
		BuffedRangeHandle = PawnAbilitySystem->RegisterGameplayTagEvent(MyGameplayTags::Status_BuffedRange, EGameplayTagEventType::NewOrRemoved)
			.AddUObject(this, &AMyAIController::OnBuffedRangeChanged);
	}
	// The pawn's movement ticks after this controller's path following (a move's request), as the engine already puts it
	// after the controller (AddPawnTickDependency), so a move's first and last frames turn the pawn the same way every
	// time; left unordered, which ticked first fell to the world's tick history, and a turn could land a frame apart from
	// one world to the next
	if (ACharacter* AsCharacter = Cast<ACharacter>(InPawn); AsCharacter && GetPathFollowingComponent())
	{
		AsCharacter->GetCharacterMovement()->PrimaryComponentTick.AddPrerequisite(GetPathFollowingComponent(), GetPathFollowingComponent()->PrimaryComponentTick);
	}
	// and this controller ticks after its path following, whose move focus it turns the pawn to (left unordered, a world
	// could aim at last frame's focus)
	if (GetPathFollowingComponent()) AddTickPrerequisiteComponent(GetPathFollowingComponent());
	// On a pattern: registered now, stepped in spawn order; it starts once the pawn has its abilities (its first step, a
	// health mark or a wake, whichever comes first), with no target (the boss's marks settle before it sees anyone)
	if (UsesPattern() && PatternDriver)
	{
		PatternSalt = AMyPatternStepper::Register(this);
	}
}

void AMyAIController::EnsurePatternStarted()
{
	if (!UsesPattern() || !PatternDriver || PatternDriver->IsRunning()) return;
	const APawn* Me = GetPawn();
	// The pawn's grants come in its BeginPlay, after possession: the pattern reads which slots are filled when it starts
	if (!Me || !Me->HasActorBegunPlay()) return;
	PatternDriver->StartPattern(Pattern->Definition, PatternSalt);
	PatternWokeFrame = GFrameCounter;
}

void AMyAIController::SetPatternRunning(bool bRunning)
{
	if (!UsesPattern() || !PatternDriver) return;
	if (!bRunning)
	{
		// Frozen: it steps no more and stops moving, but keeps its state, and its health marks still settle
		bPatternFrozen = true;
		StopMovement();
		return;
	}
	EnsurePatternStarted();
	bPatternFrozen = false;
	PatternWokeFrame = GFrameCounter;
}

bool AMyAIController::IsPatternRunning() const
{
	return PatternDriver && PatternDriver->IsRunning() && !bPatternFrozen;
}

int32 AMyAIController::GetPatternPhase() const
{
	return PatternDriver ? PatternDriver->GetPhase() : -1;
}

#if WITH_EDITOR
FString AMyAIController::DescribePatternForTest() const
{
	return PatternDriver ? PatternDriver->Describe() : FString();
}

TArray<FString> AMyAIController::GetPatternLogForTest() const
{
	return PatternDriver ? PatternDriver->GetLog() : TArray<FString>();
}
#endif

void AMyAIController::OnBuffedRangeChanged(const FGameplayTag Tag, int32 Count)
{
	AttackRange = Count > 0 ? BuffedAttackRange : UnbuffedAttackRange;
}

void AMyAIController::OnUnPossess()
{
	WayDown = FVector::ZeroVector;
	if (PatternDriver) PatternDriver->StopPattern();
	if (ACharacter* AsCharacter = GetPawn<ACharacter>(); AsCharacter && GetPathFollowingComponent())
	{
		AsCharacter->GetCharacterMovement()->PrimaryComponentTick.RemovePrerequisite(GetPathFollowingComponent(), GetPathFollowingComponent()->PrimaryComponentTick);
	}
	if (PawnAbilitySystem.IsValid() && PawnEventHandle.IsValid())
	{
		PawnAbilitySystem->RemoveGameplayEventTagContainerDelegate(RespondedEvents, PawnEventHandle);
	}
	if (PawnAbilitySystem.IsValid() && BuffedRangeHandle.IsValid())
	{
		PawnAbilitySystem->RegisterGameplayTagEvent(MyGameplayTags::Status_BuffedRange, EGameplayTagEventType::NewOrRemoved).Remove(BuffedRangeHandle);
	}
	PawnEventHandle.Reset();
	BuffedRangeHandle.Reset();
	PawnAbilitySystem.Reset();
	Super::OnUnPossess();
}

void AMyAIController::OnPawnGameplayEvent(FGameplayTag Event, const FGameplayEventData* Payload)
{
	// On a pattern, a health mark settles its phases inside the hit that crossed it (their entries are the moves)
	if (UsesPattern() && PatternDriver)
	{
		EnsurePatternStarted();
		PatternDriver->SettlePattern();
		return;
	}
	UAssAbilitySystemComponent* ASC = Cast<UAssAbilitySystemComponent>(PawnAbilitySystem.Get());
	const AMyCharacter* Me = GetPawn<AMyCharacter>();
	if (!ASC || !Me) return;
	for (const FAIEventResponse& Response : EventResponses)
	{
		if (!Response.Event.MatchesTagExact(Event)) continue;
		for (const TSoftObjectPtr<UAssAbilityTemplate>& Template : Response.Templates)
		{
			const FGameplayAbilitySpecHandle Grant = Me->FindGrant(Template);
			if (Grant.IsValid()) ASC->TryActivateGrant(Grant);
		}
	}
}
