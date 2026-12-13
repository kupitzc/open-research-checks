#include "OpenGameSave.h"

#include "Kismet/GameplayStatics.h"

namespace OpenGameProfileData
{
    constexpr TCHAR SlotName[] = TEXT("OpenGamePreferencesV1");
    constexpr int32 UserIndex = 0;

    float ClampFinite(float Value, float Minimum, float Maximum, float Fallback)
    {
        return FMath::IsFinite(Value) ? FMath::Clamp(Value, Minimum, Maximum) : Fallback;
    }

    void Sanitize(UOpenGameSave& Data)
    {
        const UOpenGameSave& Defaults = *GetDefault<UOpenGameSave>();
        Data.MouseSensitivity = ClampFinite(Data.MouseSensitivity, 0.1f, 5.0f, Defaults.MouseSensitivity);
        Data.FieldOfView = ClampFinite(Data.FieldOfView, 60.0f, 120.0f, Defaults.FieldOfView);
        Data.MasterVolume = ClampFinite(Data.MasterVolume, 0.0f, 1.0f, Defaults.MasterVolume);
        Data.BestMissionSeconds = ClampFinite(Data.BestMissionSeconds, 0.0f, TNumericLimits<float>::Max(), Defaults.BestMissionSeconds);
        Data.CompletedOperations = FMath::Max(0, Data.CompletedOperations);
    }
}

UOpenGameSave* UOpenGameSave::LoadOrCreateProfile()
{
    using namespace OpenGameProfileData;
    if (UGameplayStatics::DoesSaveGameExist(SlotName, UserIndex))
    {
        auto* LoadedProfile = Cast<UOpenGameSave>(UGameplayStatics::LoadGameFromSlot(SlotName, UserIndex));
        if (LoadedProfile && LoadedProfile->SchemaVersion == GetDefault<UOpenGameSave>()->SchemaVersion)
        {
            Sanitize(*LoadedProfile);
            return LoadedProfile;
        }
    }
    return Cast<UOpenGameSave>(UGameplayStatics::CreateSaveGameObject(UOpenGameSave::StaticClass()));
}

bool UOpenGameSave::SaveProfile(UOpenGameSave* Profile)
{
    using namespace OpenGameProfileData;
    if (!IsValid(Profile) || Profile->SchemaVersion != GetDefault<UOpenGameSave>()->SchemaVersion) return false;
    Sanitize(*Profile);
    return UGameplayStatics::SaveGameToSlot(Profile, SlotName, UserIndex);
}
