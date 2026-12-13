#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "OpenGameSave.generated.h"

UCLASS(BlueprintType)
class OPENGAMEPROFILE_API UOpenGameSave : public USaveGame
{
    GENERATED_BODY()

public:
    UPROPERTY(VisibleAnywhere, BlueprintReadWrite, Category="OpenGame|Profile")
    int32 SchemaVersion = 1;

    UPROPERTY(VisibleAnywhere, BlueprintReadWrite, Category="OpenGame|Settings")
    float MouseSensitivity = 1.0f;

    UPROPERTY(VisibleAnywhere, BlueprintReadWrite, Category="OpenGame|Settings")
    float FieldOfView = 90.0f;

    UPROPERTY(VisibleAnywhere, BlueprintReadWrite, Category="OpenGame|Settings")
    float MasterVolume = 1.0f;

    UPROPERTY(VisibleAnywhere, BlueprintReadWrite, Category="OpenGame|Settings")
    bool bInvertY = false;

    UPROPERTY(VisibleAnywhere, BlueprintReadWrite, Category="OpenGame|Operations")
    int32 CompletedOperations = 0;

    UPROPERTY(VisibleAnywhere, BlueprintReadWrite, Category="OpenGame|Operations")
    float BestMissionSeconds = 0.0f;

    /** Returns a local profile in memory. The caller keeps a reflected reference across frames. */
    static UOpenGameSave* LoadOrCreateProfile();
    static bool SaveProfile(UOpenGameSave* Profile);
};
