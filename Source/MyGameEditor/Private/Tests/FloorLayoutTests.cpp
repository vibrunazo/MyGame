// FFloorLayoutGenerator rules, checked over many seeds with a small synthetic room catalogue.
// Run: UnrealEditor-Cmd MyGame.uproject -ExecCmds="Automation RunTests MyGame.Layout; Quit" -unattended -nullrhi

#include "Misc/AutomationTest.h"
#include "Level/FloorLayout.h"
#include "Level/TileTemplate.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	UTileTemplate* MakeTemplate(ETileType Type, int32 Difficulty, bool bDoored)
	{
		UTileTemplate* Room = NewObject<UTileTemplate>(GetTransientPackage());
		Room->TileType = Type;
		Room->Difficulty = Difficulty;
		Room->bIsDoored = bDoored;
		Room->bIsWalled = bDoored;
		Room->AddToRoot();
		return Room;
	}

	// One start room, plain and doored fight rooms at every difficulty, a boss and a treasure room
	TArray<UTileTemplate*> MakeCatalogue()
	{
		TArray<UTileTemplate*> Catalogue = { MakeTemplate(ETileType::Empty, 0, false), MakeTemplate(ETileType::Boss, 9, true), MakeTemplate(ETileType::Treasure, 0, false) };
		for (int32 Difficulty = 0; Difficulty <= 3; Difficulty++)
		{
			Catalogue.Add(MakeTemplate(ETileType::Enemies, Difficulty, false));
			Catalogue.Add(MakeTemplate(ETileType::Enemies, Difficulty, true));
		}
		return Catalogue;
	}

	void ReleaseCatalogue(const TArray<UTileTemplate*>& Catalogue)
	{
		for (UTileTemplate* Room : Catalogue) Room->RemoveFromRoot();
	}

	bool Adjacent(FIntPoint A, FIntPoint B) { return FMath::Abs(A.X - B.X) + FMath::Abs(A.Y - B.Y) == 1; }

	FFloorLayout Generate(int32 Seed, int32 NumTiles, const TArray<UTileTemplate*>& Catalogue, int32 Floor = 1)
	{
		FFloorLayoutParams Params;
		Params.NumTiles = NumTiles;
		Params.Floor = Floor;
		FRandomStream Stream(Seed);
		return FFloorLayoutGenerator::Generate(Params, Catalogue, Stream);
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFloorLayoutDeterminismTest, "MyGame.Layout.Determinism", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FFloorLayoutDeterminismTest::RunTest(const FString& Parameters)
{
	const TArray<UTileTemplate*> Catalogue = MakeCatalogue();
	for (int32 Seed = 1; Seed <= 500; Seed++)
	{
		const FFloorLayout A = Generate(Seed, 7, Catalogue), B = Generate(Seed, 7, Catalogue);
		bool bSame = A.Tiles.Num() == B.Tiles.Num();
		for (int32 i = 0; bSame && i < A.Tiles.Num(); i++)
		{
			bSame = A.Tiles[i].Coord == B.Tiles[i].Coord && A.Tiles[i].Template == B.Tiles[i].Template && A.Tiles[i].bMinibossReward == B.Tiles[i].bMinibossReward;
		}
		if (!bSame) AddError(FString::Printf(TEXT("seed %d gave two different layouts"), Seed));
	}
	ReleaseCatalogue(Catalogue);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFloorLayoutRulesTest, "MyGame.Layout.Rules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FFloorLayoutRulesTest::RunTest(const FString& Parameters)
{
	const TArray<UTileTemplate*> Catalogue = MakeCatalogue();
	int32 Failures = 0, WithTreasure = 0, Runs = 0;
	auto Fail = [&](int32 Seed, int32 NumTiles, const TCHAR* What)
	{
		if (Failures++ < 20) AddError(FString::Printf(TEXT("seed %d, %d rooms: %s"), Seed, NumTiles, What));
	};
	for (int32 NumTiles = 4; NumTiles <= 13; NumTiles++)
	{
		for (int32 Seed = 1; Seed <= 1000; Seed++, Runs++)
		{
			const FFloorLayout Layout = Generate(Seed, NumTiles, Catalogue);
			const TArray<FPlannedTile>& Tiles = Layout.Tiles;
			if (Tiles.Num() < NumTiles || Tiles.Num() > NumTiles + 1) { Fail(Seed, NumTiles, TEXT("wrong room count")); continue; }
			TSet<FIntPoint> Cells;
			for (const FPlannedTile& R : Tiles) Cells.Add(R.Coord);
			if (Cells.Num() != Tiles.Num()) Fail(Seed, NumTiles, TEXT("two rooms on one cell"));
			if (Tiles[0].Coord != FIntPoint::ZeroValue || !Tiles[0].Template || Tiles[0].Template->TileType != ETileType::Empty) Fail(Seed, NumTiles, TEXT("the start isn't an empty tile at 0,0"));
			const FPlannedTile& Boss = Tiles[NumTiles - 1];
			if (!Boss.Template || Boss.Template->TileType != ETileType::Boss) Fail(Seed, NumTiles, TEXT("the walk doesn't end in the boss tile"));
			for (int32 i = 1; i < NumTiles; i++)
			{
				if (!Adjacent(Tiles[i].Coord, Tiles[i - 1].Coord)) Fail(Seed, NumTiles, TEXT("the walk jumps"));
				if (Tiles[i].Coord.Y < Tiles[i - 1].Coord.Y) Fail(Seed, NumTiles, TEXT("the walk went left"));
				if (i < NumTiles - 1 && (!Tiles[i].Template || Tiles[i].Template->TileType != ETileType::Enemies)) Fail(Seed, NumTiles, TEXT("a middle tile isn't a fight tile"));
			}
			for (int32 i = 0; i < NumTiles; i++)
			{
				if (!Tiles[i].bMinibossReward) continue;
				if (i < 2 || i > NumTiles - 2) Fail(Seed, NumTiles, TEXT("doored room too close to the start or the end"));
				if (!Tiles[i].Template || !Tiles[i].Template->bIsDoored) Fail(Seed, NumTiles, TEXT("the miniboss room isn't doored"));
				for (int32 j = i + 1; j < NumTiles; j++)
				{
					if (Tiles[j].bMinibossReward && j / 5 == i / 5) Fail(Seed, NumTiles, TEXT("two doored rooms in one block of five"));
				}
			}
			if (Tiles.Num() == NumTiles + 1)
			{
				WithTreasure++;
				const FPlannedTile& Treasure = Tiles.Last();
				if (!Treasure.Template || Treasure.Template->TileType != ETileType::Treasure) Fail(Seed, NumTiles, TEXT("the extra tile isn't the treasure tile"));
				if (Adjacent(Treasure.Coord, Boss.Coord)) Fail(Seed, NumTiles, TEXT("treasure next to the boss"));
				bool bTouchesWalk = false;
				for (int32 i = 0; i < NumTiles; i++) bTouchesWalk |= Adjacent(Treasure.Coord, Tiles[i].Coord);
				if (!bTouchesWalk) Fail(Seed, NumTiles, TEXT("the treasure room doesn't touch the walk"));
			}
		}
	}
	AddInfo(FString::Printf(TEXT("%d layouts, %d with a treasure room, %d rule breaks"), Runs, WithTreasure, Failures));
	ReleaseCatalogue(Catalogue);
	return true;
}

// The bosses take the floors in turn by their Boss number, and a boss added to the catalogue leaves the first boss's
// floors exactly as they were (the same tiles from the same draws)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFloorLayoutBossByFloorTest, "MyGame.Layout.BossByFloor", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FFloorLayoutBossByFloorTest::RunTest(const FString& Parameters)
{
	const TArray<UTileTemplate*> OneBoss = MakeCatalogue();
	TArray<UTileTemplate*> TwoBosses = OneBoss;
	UTileTemplate* First = *OneBoss.FindByPredicate([](const UTileTemplate* Tile) { return Tile->TileType == ETileType::Boss; });
	UTileTemplate* Second = MakeTemplate(ETileType::Boss, 9, true);
	Second->BossNumber = 2;
	// before the first in the catalogue: the order there doesn't decide whose floor it is
	TwoBosses.Insert(Second, 0);
	int32 Failures = 0;
	auto Fail = [&](int32 Seed, int32 Floor, const TCHAR* What)
	{
		if (Failures++ < 20) AddError(FString::Printf(TEXT("seed %d, floor %d: %s"), Seed, Floor, What));
	};
	for (int32 Seed = 1; Seed <= 500; Seed++)
	{
		for (int32 Floor = 1; Floor <= 5; Floor++)
		{
			const int32 NumTiles = 7 + Floor;
			const FFloorLayout With = Generate(Seed, NumTiles, TwoBosses, Floor);
			const UTileTemplate* Boss = With.Tiles.IsValidIndex(NumTiles - 1) ? With.Tiles[NumTiles - 1].Template.Get() : nullptr;
			if (Boss != (Floor % 2 == 1 ? First : Second)) Fail(Seed, Floor, TEXT("the wrong boss for the floor"));
			for (int32 i = 0; i < NumTiles - 1 && i < With.Tiles.Num(); i++)
			{
				if (With.Tiles[i].Template && With.Tiles[i].Template->TileType == ETileType::Boss) Fail(Seed, Floor, TEXT("a boss tile before the last room"));
			}
			if (Floor % 2 == 0) continue;
			const FFloorLayout Without = Generate(Seed, NumTiles, OneBoss, Floor);
			bool bSame = With.Tiles.Num() == Without.Tiles.Num();
			for (int32 i = 0; bSame && i < With.Tiles.Num(); i++)
			{
				bSame = With.Tiles[i].Coord == Without.Tiles[i].Coord && With.Tiles[i].Template == Without.Tiles[i].Template
					&& With.Tiles[i].bMinibossReward == Without.Tiles[i].bMinibossReward;
			}
			if (!bSame) Fail(Seed, Floor, TEXT("the second boss in the catalogue changed the first boss's floor"));
		}
	}
	ReleaseCatalogue(TwoBosses);
	return true;
}

// The tiles that introduce the second boss stand right before its room, in their order, on its first floor (2) and on no
// other; every other tile, and every other floor, is as it is without them
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFloorLayoutBossIntroductionsTest, "MyGame.Layout.BossIntroductions", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FFloorLayoutBossIntroductionsTest::RunTest(const FString& Parameters)
{
	TArray<UTileTemplate*> Plain = MakeCatalogue();
	UTileTemplate* Second = MakeTemplate(ETileType::Boss, 9, true);
	Second->BossNumber = 2;
	Plain.Add(Second);
	TArray<UTileTemplate*> Intros;
	for (int32 i = 0; i < 3; i++)
	{
		UTileTemplate* Intro = MakeTemplate(ETileType::Enemies, 1, true);
		Intro->IntroducesBoss = 2;
		Intro->IntroOrder = i + 1;
		Intros.Add(Intro);
	}
	// among the others in the catalogue, and not in their order: neither decides anything
	TArray<UTileTemplate*> Catalogue = Plain;
	Catalogue.Insert(Intros[2], 0);
	Catalogue.Insert(Intros[0], 4);
	Catalogue.Add(Intros[1]);
	int32 Failures = 0;
	auto Fail = [&](int32 Seed, int32 Floor, const TCHAR* What)
	{
		if (Failures++ < 20) AddError(FString::Printf(TEXT("seed %d, floor %d: %s"), Seed, Floor, What));
	};
	for (int32 Seed = 1; Seed <= 500; Seed++)
	{
		for (int32 Floor = 1; Floor <= 5; Floor++)
		{
			const int32 NumTiles = 5 + Floor, FirstIntro = NumTiles - 1 - Intros.Num();
			const FFloorLayout With = Generate(Seed, NumTiles, Catalogue, Floor), Without = Generate(Seed, NumTiles, Plain, Floor);
			if (With.Tiles.Num() != Without.Tiles.Num())
			{
				Fail(Seed, Floor, TEXT("another number of tiles"));
				continue;
			}
			for (int32 i = 0; i < With.Tiles.Num(); i++)
			{
				const FPlannedTile& A = With.Tiles[i];
				const FPlannedTile& B = Without.Tiles[i];
				const bool bIntro = Floor == 2 && i >= FirstIntro && i < NumTiles - 1;
				if (A.Coord != B.Coord || A.bMinibossReward != B.bMinibossReward) Fail(Seed, Floor, TEXT("the floor's shape or its reward room changed"));
				if (A.Template != (bIntro ? Intros[i - FirstIntro] : B.Template.Get())) Fail(Seed, Floor, bIntro ? TEXT("an introduction isn't in its place") : TEXT("another tile changed"));
			}
		}
	}
	ReleaseCatalogue(Catalogue);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFloorLayoutEmptyCatalogueTest, "MyGame.Layout.EmptyCatalogue", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FFloorLayoutEmptyCatalogueTest::RunTest(const FString& Parameters)
{
	AddExpectedError(TEXT("No room in the catalogue"), EAutomationExpectedErrorFlags::Contains, 0);
	const FFloorLayout Layout = Generate(42, 7, {});
	TestEqual(TEXT("the walk still has its cells"), Layout.Tiles.Num(), 7);
	for (const FPlannedTile& R : Layout.Tiles) TestNull(TEXT("no room without a catalogue"), R.Template.Get());
	return true;
}

#endif
