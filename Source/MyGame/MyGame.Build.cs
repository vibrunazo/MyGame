// Copyright 1998-2019 Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;

public class MyGame : ModuleRules
{
	public MyGame(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// headers are included by path from the module root (e.g. "Abilities/..."), also by MyGameEditor
		PublicIncludePaths.Add(ModuleDirectory);

		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "GameplayAbilities", "GameplayTasks", "GameplayTags", "AssCore", "AssCombat", "AssAttributes", "AssPattern", "AssDriver", "UMG", "Slate", "SlateCore", "AIModule", "NavigationSystem", "Niagara", "NiagaraAnimNotifies", "PCG" });
		PrivateDependencyModuleNames.AddRange(new string[] { "EngineSettings" });
	}
}
