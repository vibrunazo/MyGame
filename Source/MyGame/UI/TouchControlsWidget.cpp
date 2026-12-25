#include "TouchControlsWidget.h"
#include "ActionButtonWidget.h"
#include "../Player/AutoTargetComponent.h"
#include "../Player/MyPlayerController.h"

#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Image.h"
#include "Engine/World.h"
#include "Rendering/DrawElements.h"
#include "UObject/UObjectIterator.h"

namespace
{
	const FLinearColor Idle(0.02f, 0.03f, 0.06f, 0.45f);
	const FLinearColor Pressed(0.9f, 0.55f, 0.1f, 0.65f);
	const FLinearColor Edge(1.f, 1.f, 1.f, 0.35f);

	FTouchButton At(EInput Slot, double Left, double Up, float Diameter)
	{
		FTouchButton Button;
		Button.Slot = Slot;
		Button.Offset = FVector2D(Left, Up);
		Button.Diameter = Diameter;
		return Button;
	}
}

UTouchControlsWidget::UTouchControlsWidget(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
	, Disc(FSlateRoundedBoxBrush(FLinearColor::White, Edge, 3.f))
	, Ring(FSlateRoundedBoxBrush(FLinearColor::Transparent, FLinearColor(1.f, 1.f, 1.f, 0.9f), 6.f))
{
	// the punch where the thumb rests, the others around it as on a gamepad, the super moves outside their plain ones
	Buttons = {
		At(EInput::Punch, 210, 210, 200), At(EInput::Jump, 450, 150, 170), At(EInput::Kick, 395, 335, 150),
		At(EInput::Cast, 210, 430, 150), At(EInput::SuperPunch, 560, 340, 115),
		At(EInput::SuperKick, 500, 490, 115), At(EInput::SuperCast, 340, 560, 115), At(EInput::SuperJump, 170, 590, 115) };
	PauseButton = At(EInput::None, 100, 100, 100);
	PauseButton.Reach = 50.f;  // no pause by accident
	// it takes every touch on the screen: what isn't on a control goes on to the game
	SetVisibility(ESlateVisibility::Visible);
}

AMyPlayerController* UTouchControlsWidget::GetController() const
{
	return GetOwningPlayer<AMyPlayerController>();
}

UActionButtonWidget* UTouchControlsWidget::FindShownButton(EInput Input) const
{
	for (TObjectIterator<UActionButtonWidget> Button; Button; ++Button)
	{
		if (Button->GetOwningPlayer() == GetOwningPlayer() && Button->GetSlot() == Input && Button->IsConstructed() && Button->IsVisible()) return *Button;
	}
	return nullptr;
}

FVector2D UTouchControlsWidget::GetCenter(const FTouchButton& Button, const FVector2D& Size) const
{
	const FVector2D Offset = Button.Offset * GetUnit(Size);
	return FVector2D(Size.X - Offset.X, Button.Slot == EInput::None ? Offset.Y : Size.Y - Offset.Y);
}

double UTouchControlsWidget::GetMiss(const FTouchButton& Button, const FVector2D& Position, const FVector2D& Size) const
{
	return FVector2D::Distance(Position, GetCenter(Button, Size)) / GetUnit(Size) - Button.Diameter * 0.5;
}

FVector2D UTouchControlsWidget::GetButtonPosition(EInput Input) const
{
	const FTouchButton* Button = Input == EInput::None ? &PauseButton : Buttons.FindByPredicate([Input](const FTouchButton& B) { return B.Slot == Input; });
	if (!Button || !IsVisible() || (Input != EInput::None && !FindShownButton(Input))) return FVector2D::ZeroVector;
	const FGeometry& Geometry = GetCachedGeometry();
	return FVector2D(Geometry.LocalToAbsolute(GetCenter(*Button, FVector2D(Geometry.GetLocalSize()))));
}

FReply UTouchControlsWidget::NativeOnTouchStarted(const FGeometry& Geometry, const FPointerEvent& Event)
{
	AMyPlayerController* Controller = GetController();
	if (!Controller) return FReply::Unhandled();
	const FVector2D Size(Geometry.GetLocalSize());
	const FVector2D Position(Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition()));
	const double Unit = GetUnit(Size);
	const int32 Finger = Event.GetPointerIndex();
	if (GetMiss(PauseButton, Position, Size) <= PauseButton.Reach)
	{
		Controller->OnPausePressed();
		return FReply::Handled();
	}
	// a thumb lands beside a button as often as on it, so each reaches well past its circle
	const FTouchButton* Nearest = nullptr;
	double NearestMiss = 0.0;
	for (const FTouchButton& Button : Buttons)
	{
		const double Miss = GetMiss(Button, Position, Size);
		if (Miss > Button.Reach || (Nearest && Miss >= NearestMiss) || !FindShownButton(Button.Slot)) continue;
		Nearest = &Button;
		NearestMiss = Miss;
	}
	if (Nearest)
	{
		Held.Add({ Nearest->Slot, Finger, GFrameCounter });
		if (Nearest->Slot == EInput::Jump) Controller->PressJumpOrDash(StickValue);
		else Controller->HoldSlot(Nearest->Slot, true);
	}
	else if (StickFinger == INDEX_NONE && Position.X < Size.X * StickZone)
	{
		StickFinger = Finger;
		StickCenter = Position;
		MoveStick(Position, Unit);
	}
	else return FReply::Unhandled();
	return FReply::Handled().CaptureMouse(TakeWidget());
}

FReply UTouchControlsWidget::NativeOnTouchMoved(const FGeometry& Geometry, const FPointerEvent& Event)
{
	if ((int32)Event.GetPointerIndex() != StickFinger) return FReply::Unhandled();
	MoveStick(FVector2D(Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition())), GetUnit(FVector2D(Geometry.GetLocalSize())));
	return FReply::Handled();
}

FReply UTouchControlsWidget::NativeOnTouchEnded(const FGeometry& Geometry, const FPointerEvent& Event)
{
	const int32 Finger = Event.GetPointerIndex();
	if (Finger == StickFinger)
	{
		StickFinger = INDEX_NONE;
		StickValue = FVector2D::ZeroVector;
		if (AMyPlayerController* Controller = GetController()) Controller->HoldMove(StickValue);
	}
	for (FHeldButton& Button : Held)
	{
		if (Button.Finger == Finger) Button.bLetGo = true;  // on the next tick, so the shortest tap is still a press
	}
	return FReply::Handled().ReleaseMouseCapture();
}

void UTouchControlsWidget::MoveStick(const FVector2D& Position, double Unit)
{
	const double Reach = StickRadius * Unit;
	FVector2D Pull = Position - StickCenter;
	if (Pull.Size() > Reach)
	{
		// the stick follows the thumb, so turning back takes no longer than from the edge
		StickCenter = Position - Pull.GetSafeNormal() * Reach;
		Pull = Position - StickCenter;
	}
	StickThumb = Position;
	const double Push = FMath::GetMappedRangeValueClamped(StickRange, FVector2D(0.0, 1.0), Pull.Size() / Reach);
	StickValue = FVector2D(-Pull.Y, Pull.X).GetSafeNormal() * Push;
	if (AMyPlayerController* Controller = GetController()) Controller->HoldMove(StickValue);
}

void UTouchControlsWidget::LetGo(EInput Input)
{
	AMyPlayerController* Controller = GetController();
	if (Controller && Input == EInput::Jump) Controller->StopJump();
	else if (Controller) Controller->HoldSlot(Input, false);
}

void UTouchControlsWidget::ReleaseAll()
{
	for (const FHeldButton& Button : Held) LetGo(Button.Slot);
	Held.Reset();
	StickFinger = INDEX_NONE;
	StickValue = FVector2D::ZeroVector;
	if (AMyPlayerController* Controller = GetController()) Controller->HoldMove(StickValue);
}

void UTouchControlsWidget::ShowCooldown(EInput Input, float Duration)
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	Cooldowns.Add(Input, FVector2D(Now, Now + Duration));
}

void UTouchControlsWidget::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
	Super::NativeTick(Geometry, DeltaTime);
	if (const AMyPlayerController* Controller = GetController()) bJumps = Controller->GetAutoTarget()->ChooseJumpOrDash(StickValue).bJump;
	for (int32 i = Held.Num() - 1; i >= 0; --i)
	{
		// the game has read the press once a whole frame has passed since
		if (!Held[i].bLetGo || GFrameCounter <= Held[i].PressFrame + 1) continue;
		const EInput Input = Held[i].Slot;
		Held.RemoveAt(i);
		if (!Held.ContainsByPredicate([Input](const FHeldButton& Other) { return Other.Slot == Input; })) LetGo(Input);
	}
}

int32 UTouchControlsWidget::NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect, FSlateWindowElementList& Out,
	int32 LayerId, const FWidgetStyle& Style, bool bParentEnabled) const
{
	const FVector2D Size(Geometry.GetLocalSize());
	const double Unit = GetUnit(Size);
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	auto Box = [&](int32 Layer, const FVector2D& Center, const FVector2D& Extent, const FSlateBrush& Brush, const FLinearColor& Color)
	{
		FSlateDrawElement::MakeBox(Out, Layer, Geometry.ToPaintGeometry(FVector2f(Extent), FSlateLayoutTransform(FVector2f(Center - Extent * 0.5))),
			&Brush, ESlateDrawEffect::None, Color);
	};
	for (const FTouchButton& Button : Buttons)
	{
		// the jump's button is the dash's too, and shows the one it would do
		const EInput Does = Button.Slot == EInput::Jump && !bJumps && FindShownButton(EInput::Dash) ? EInput::Dash : Button.Slot;
		const UActionButtonWidget* Shown = FindShownButton(Does);
		if (!Shown) continue;
		const FVector2D Center = GetCenter(Button, Size);
		const FVector2D Extent(Button.Diameter * Unit);
		const bool bHeld = Held.ContainsByPredicate([&](const FHeldButton& Other) { return Other.Slot == Button.Slot; });
		Box(LayerId, Center, Extent, Disc, bHeld ? Pressed : Idle);
		// cooling down: a dimmed icon and a disc that grows back to the button's size
		const FVector2D* Cooldown = Cooldowns.Find(Does);
		const double Left = Cooldown && Cooldown->Y > Now ? (Cooldown->Y - Now) / FMath::Max(Cooldown->Y - Cooldown->X, 0.01) : 0.0;
		if (Left > 0.0) Box(LayerId + 1, Center, Extent * (1.0 - Left), Ring, FLinearColor::Transparent);
		if (const UImage* Icon = Cast<UImage>(Shown->GetWidgetFromName(TEXT("Icon"))))
		{
			Box(LayerId + 2, Center, Extent * 0.6, Icon->GetBrush(), FLinearColor(1.f, 1.f, 1.f, Left > 0.0 ? 0.35f : 0.95f));
		}
	}
	const FVector2D Pause = GetCenter(PauseButton, Size);
	const double Bar = PauseButton.Diameter * Unit;
	Box(LayerId, Pause, FVector2D(Bar), Disc, Idle);
	for (const double Side : { -0.12, 0.12 }) Box(LayerId + 1, Pause + FVector2D(Side * Bar, 0.0), FVector2D(0.1, 0.4) * Bar, Disc, FLinearColor(1.f, 1.f, 1.f, 0.9f));
	if (StickFinger != INDEX_NONE)
	{
		Box(LayerId, StickCenter, FVector2D(StickRadius * 2.0 * Unit), Disc, Idle);
		Box(LayerId + 1, StickThumb, FVector2D(StickRadius * 0.9 * Unit), Disc, FLinearColor(1.f, 1.f, 1.f, 0.5f));
	}
	return Super::NativePaint(Args, Geometry, CullingRect, Out, LayerId + 2, Style, bParentEnabled);
}
