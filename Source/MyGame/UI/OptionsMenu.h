#pragma once

#include "CoreMinimal.h"
#include "MyUserWidget.h"
#include "OptionsMenu.generated.h"

/**
 * The options (WBP_Options), over the main menu or the pause menu that opened them (UMainMenu): the volumes of the music and
 * of the sound effects (UVolumeOptions), heard as they change and kept when it closes. With keys or a gamepad, up and down
 * go from one to the next and left and right change it; the back and pause buttons close it.
 */
UCLASS()
class MYGAME_API UOptionsMenu : public UMyUserWidget
{
	GENERATED_BODY()

public:
	void Close();
	FSimpleMulticastDelegate OnClosed;

protected:
	void NativeConstruct() override;
	void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	// Played as the effects' volume changes, to hear it
	UPROPERTY(EditDefaultsOnly, Category = "Options")
	TObjectPtr<class USoundBase> EffectsSample;
	// Played from the first change of the music's volume until this closes, where no music plays (the main menu)
	UPROPERTY(EditDefaultsOnly, Category = "Options")
	TObjectPtr<class USoundBase> MusicSample;
	// A row's label, and the same while keys and gamepad change that row
	UPROPERTY(EditDefaultsOnly, Category = "Options")
	FLinearColor LabelColor = FLinearColor::White;
	UPROPERTY(EditDefaultsOnly, Category = "Options")
	FLinearColor FocusedLabelColor = FLinearColor(1.f, 0.74f, 0.18f);

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<class USlider> MusicSlider;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<class UProgressBar> MusicFill;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<class UTextBlock> MusicLabel;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> MusicText;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<USlider> EffectsSlider;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UProgressBar> EffectsFill;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> EffectsLabel;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> EffectsText;
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<class UButton> BackButton;

private:
	UFUNCTION()
	void OnMusicChanged(float Value);
	UFUNCTION()
	void OnEffectsChanged(float Value);
	UFUNCTION()
	void PlayEffectsSample();
	UFUNCTION()
	void OnBack() { Close(); }
	void ShowVolumes();

	UPROPERTY()
	TObjectPtr<class UAudioComponent> MusicSampleRef;
};
