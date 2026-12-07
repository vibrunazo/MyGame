#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "GameplayTagContainer.h"
#include "Templates/SubclassOf.h"
#include "MyGameEditorLibrary.generated.h"

class USoundCue;
class USoundWave;
class UAnimMontage;
class UGameplayEffect;
class UAnimationAsset;
class UAnimSequence;
class UAnimBlueprint;
class UBlendSpace;
class USkeletalMesh;
class USkeleton;

/**
 * Editor-only helpers for scripts (Python commandlets, editor utilities) where the engine exposes no scripting API.
 */
UCLASS()
class MYGAMEEDITOR_API UMyGameEditorLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * SoundCue graphs can't be edited from scripts. Replaces a SoundCue's whole graph with one Wave Player per wave, behind a Random node when there are several
	 * (picks without repeating until all have played), keeping the editor graph in sync. Cue-level volume/pitch
	 * multipliers and attenuation are kept.
	 */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Audio")
	static bool RebuildSoundCueFromWaves(USoundCue* Cue, const TArray<USoundWave*>& Waves, bool bLooping);

	/**
	 * A montage's composite sections, which scripts can't read: a JSON array of {"name", "start", "next"} in the
	 * montage's order (start in seconds of montage time; next is the section it links to, "None" when it ends there).
	 */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Dump")
	static FString DescribeMontageSections(UAnimMontage* Montage);

	/** The objects whose outer is Object (one level), by path: an asset's instanced subobjects that scripts can't list. */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Dump")
	static TArray<FString> ListSubobjects(UObject* Object);

	/**
	 * Starts the strict recorder (UCombatRecorder) in the world of WorldContext, following each actor under its role
	 * name (Roles and Actors pair up). A recording already running is stopped and dropped.
	 */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing", meta = (WorldContext = "WorldContext"))
	static bool StartCombatRecord(UObject* WorldContext, const TArray<FString>& Roles, const TArray<AActor*>& Actors);

	/**
	 * Test only (the strict recorder's deliberate breaks): replaces the tags a gameplay effect's Target Tags component
	 * adds to its target, in memory, and returns the ones it added before. Never saved.
	 */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static FGameplayTagContainer SetEffectGrantedTagsForTest(TSubclassOf<UGameplayEffect> Effect, const FGameplayTagContainer& Added);

	/** Test only: a property's value as the editor's text (what copy and paste use), "" when the object has no such property. */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static FString GetPropertyTextForTest(UObject* Object, FName Property);

	/** Test only: sets a property from the editor's text, in memory, on a default or an instance alike. Never saved. */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static bool SetPropertyTextForTest(UObject* Object, FName Property, const FString& Text);

	/** A blend space's grid and triangles made again from its samples and axes, as its editor does after an edit (the
	 *  engine does it nowhere else): for a script that writes a blend space's samples (mygame_tools/boss2.py). */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Editor")
	static bool ResampleBlendSpace(UBlendSpace* BlendSpace);

	/** The cancel matrix's query: these roles of the running recording add, per frame, the abilities they could start. */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static void QueryCombatRecordRoles(const TArray<FString>& Roles);

	/** Stops the strict recorder and returns its record as JSON ("" when none ran). */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static FString StopCombatRecord();

	/**
	 * Moves an animation asset to another skeleton in place, so its path, its notifies and everything referring to it
	 * stay (the move to the UE5 mannequin, Step 0c). A sequence takes its tracks and curves from Retargeted, a copy the
	 * IK retargeter made of it on the new skeleton; a montage, blend space or pose asset only changes skeleton (its
	 * sequences are moved themselves). The asset is left dirty, for the caller to save.
	 */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Animation")
	static bool MoveAnimationToSkeleton(UAnimationAsset* Asset, USkeletalMesh* Mesh, UAnimSequence* Retargeted);

	/** Points an animation Blueprint at another skeleton in place, refreshes its nodes and compiles it. */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Animation")
	static bool MoveAnimBlueprintToSkeleton(UAnimBlueprint* Blueprint, USkeletalMesh* Mesh);

	/**
	 * Where a hit window samples Bone at montage time Position (the montage's skeleton's component space): the game's
	 * own sampling (AAssHitBox::MontageBoneInComponent). Identity and false when the montage plays no animation data there.
	 */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Animation")
	static bool MontageBoneForTest(UAnimMontage* Montage, FName Bone, float Position, FTransform& Transform);

	/** Adds a socket to a skeleton, or sets it when the skeleton has one by that name (a socket's names are read-only to scripts). */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Animation")
	static bool SetSkeletonSocket(USkeleton* Skeleton, FName Socket, FName Bone, const FTransform& Local);

	/** Test setup (Ass Step 7): Pawn takes Target's attack token (its UAssTokenArbiterComponent). False when refused or Target has no arbiter. */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static bool RequestTokenForTest(AActor* Target, AActor* Pawn);

	/** Test setup: Target's arbiter holds no token (every character in the world lets go), before each scenario. */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static bool ClearTokensForTest(AActor* Target);

	/**
	 * The plugin's checks of a pattern (AssPatternCheck) for the character that runs it: its slots are the character
	 * Blueprint's grants, its phase effects the pattern asset's own list. Each finding as "error: ..." or "warning: ...";
	 * none when the pattern is sound. PawnClass may be none: the slots then aren't checked.
	 */
	UFUNCTION(BlueprintCallable, Category = "MyGame|Testing")
	static TArray<FString> CheckPattern(const class UMyPatternAsset* Pattern, TSubclassOf<class AMyCharacter> PawnClass);
};
