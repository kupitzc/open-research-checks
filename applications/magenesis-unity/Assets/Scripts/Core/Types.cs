using System;
using System.Collections.Generic;

namespace Magenesis.Core
{
    public enum Element
    {
        Fire = 0,
        Frost = 1,
        Verdure = 2,
        Void = 3,
        Radiance = 4
    }

    public enum PairReaction
    {
        None = 0,
        ThermalShock, // Fire + Frost
        Wildfire,     // Fire + Verdure
        HellfireAsh,  // Fire + Void
        SolarForge,   // Fire + Radiance
        RimeBloom,    // Frost + Verdure
        Permafrost,   // Frost + Void
        PrismAegis,   // Frost + Radiance
        Blight,       // Verdure + Void
        Overgrowth,   // Verdure + Radiance
        Eclipse       // Void + Radiance
    }

    public enum WordId
    {
        Strike,    // 1-2 sockets: heavy single-target elemental hit
        Ward,      // 1-2 sockets: Ward + elemental defensive boon
        Cleave,    // 1-2 sockets: hits ALL enemies
        Siphon,    // 1-2 sockets: deals damage & heals 50%
        Hex,       // 1-2 sockets: heavy Burn/Chill/Rot + draws 1 Word
        Catalyze,  // 1-2 sockets: detonates existing Burn & Rot for instant burst
        Amplify,   // 1 socket (Engine): boosts ALL other dice in tray by +2 (can push into SURGE!)
        Transmute, // 1 socket (Engine): draws +2 Words & +1 Free Reroll
        Mirror,    // 1 socket (Engine): grants Ward + clones your highest tray die this turn
        Nova       // 2 sockets REQUIRED (Finisher): 1.5x combined power & triggers Pair Reaction TWICE!
    }

    public enum RuneId
    {
        None = 0,
        Focus,   // +2 to every socketed die (pushes dice into SURGE!)
        Surge,   // SURGE triggers on max OR max-1 and multiplies x2.0!
        Echo,    // Repeats next turn at 60% power
        Fork,    // Single-target attacks hit ALL enemies
        Empower, // Unlocks a 3rd Gemstone Die socket for gigantic casts
        Pierce   // Ignores enemy Ward completely
    }

    /// <summary>
    /// Balatro-style Gemstone Die Enchantments — immediately legible, build-defining, and fun to hunt at the Forge!
    /// </summary>
    public enum DieEnchant
    {
        None = 0,
        Glass,    // x2 POWER! Cracks down a die step (min d4) if cast on a natural 1
        Loaded,   // Never rolls below half its faces (d6 -> 3..6, d8 -> 4..8, d12 -> 6..12)
        Growing,  // Permanently gains +1 GrowthBonus across the ENTIRE RUN every time it SURGEs!
        Twin,     // When cast, returns a temporary echo copy (value -2, min 1) back into your tray this turn!
        Volatile  // Triggers GOLDEN SURGE on the top TWO faces (max AND max-1)!
    }

    public enum Outcome
    {
        InProgress = 0,
        Victory = 1,
        Defeat = 2
    }

    [Serializable]
    public class WordCard
    {
        public string InstanceId;
        public WordId Word;
        public RuneId Rune;

        public WordCard(string instanceId, WordId word, RuneId rune = RuneId.None)
        {
            InstanceId = instanceId;
            Word = word;
            Rune = rune;
        }

        public WordCard Clone() => new WordCard(InstanceId, Word, Rune);
        public string DisplayName => Rune == RuneId.None ? Word.ToString() : $"{Rune} {Word}";
        public int MinSockets => Word == WordId.Nova ? 2 : 1;
        public int MaxSockets
        {
            get
            {
                if (Word == WordId.Amplify || Word == WordId.Transmute || Word == WordId.Mirror)
                    return Rune == RuneId.Empower ? 2 : 1;
                return Rune == RuneId.Empower ? 3 : 2;
            }
        }
    }

    [Serializable]
    public class GemDie
    {
        public string InstanceId;
        public string SpecimenName;
        public Element Element;
        public int Sides; // 4, 6, 8, 10, 12, 20
        public DieEnchant Enchant;
        public int GrowthBonus;   // Permanent scaling for Growing dice!
        public int RolledValue;   // Rolled at turn start (input randomness!)
        public int TurnTempBonus; // Temporary boosts from Amplify / Solar Forge / Twin Hourglass
        public bool IsLocked;     // Right-click lock keeps rolled face across Rerolls & Turns
        public bool IsEphemeral;  // Temporary copy created by Twin / Mirror (vanishes when spent or end of turn)

        public GemDie(string instanceId, string specimenName, Element element, int sides, DieEnchant enchant = DieEnchant.None)
        {
            InstanceId = instanceId;
            SpecimenName = specimenName;
            Element = element;
            Sides = sides;
            Enchant = enchant;
        }

        public GemDie Clone()
        {
            return new GemDie(InstanceId, SpecimenName, Element, Sides, Enchant)
            {
                GrowthBonus = GrowthBonus,
                RolledValue = RolledValue,
                TurnTempBonus = TurnTempBonus,
                IsLocked = IsLocked,
                IsEphemeral = IsEphemeral
            };
        }

        public int DisplayedFace => Math.Max(1, RolledValue + TurnTempBonus);

        public bool IsRolledSurge(RuneId rune = RuneId.None)
        {
            if (RolledValue <= 0) return false;
            int effFace = DisplayedFace + (rune == RuneId.Focus ? 2 : 0);
            int threshold = (Enchant == DieEnchant.Volatile || rune == RuneId.Surge) ? Math.Max(2, Sides - 1) : Sides;
            return effFace >= threshold;
        }

        public int ComputeContribution(RuneId rune)
        {
            int val = DisplayedFace + GrowthBonus + (rune == RuneId.Focus ? 2 : 0);
            if (Enchant == DieEnchant.Glass) val *= 2;
            return Math.Max(1, val);
        }

        public string EnchantBadge
        {
            get
            {
                switch (Enchant)
                {
                    case DieEnchant.Glass: return "GLASS x2";
                    case DieEnchant.Loaded: return "LOADED";
                    case DieEnchant.Growing: return GrowthBonus > 0 ? $"GROW +{GrowthBonus}" : "GROWING";
                    case DieEnchant.Twin: return "TWIN";
                    case DieEnchant.Volatile: return "VOLATILE";
                    default: return string.Empty;
                }
            }
        }
    }

    [Serializable]
    public class EnemyIntent
    {
        public WordId Word;
        public Element PrimaryElement;
        public Element? SecondaryElement;
        public PairReaction Reaction;
        public int PrimaryDieSides;
        public int PrimaryRoll;
        public int SecondaryDieSides;
        public int SecondaryRoll;
        public bool Surged;
        public int ExactMagnitude;
        public string Description;
    }

    [Serializable]
    public class Combatant
    {
        public string Id;
        public string Name;
        public string ArtKey;
        public bool IsPlayer;
        public bool IsEliteOrBoss;
        public int Hp;
        public int MaxHp;
        public int Ward;
        public int ReflectPercent; // Prism Aegis reflects blocked dmg back!
        public int Burn;           // Spikes at start of turn & halves (10 -> 5 -> 2 -> 1)
        public int Chill;          // Reduces outgoing dmg & triggers +50% SHATTER on next hit!
        public int Rot;            // Ignores Ward & escalates +2 every turn!

        public EnemyIntent NextIntent;
        public bool IsAlive => Hp > 0;

        public Combatant(string id, string name, string artKey, int maxHp, bool isPlayer = false, bool isEliteOrBoss = false)
        {
            Id = id;
            Name = name;
            ArtKey = artKey;
            MaxHp = maxHp;
            Hp = maxHp;
            IsPlayer = isPlayer;
            IsEliteOrBoss = isEliteOrBoss;
        }
    }

    public class CastPreview
    {
        public string SpellTitle;
        public string CardArtKey;
        public Element PrimaryElement;
        public Element? SecondaryElement;
        public PairReaction Reaction;
        public int ExactPower;
        public int EstimatedDamage;
        public bool WillSurge;
        public bool WillShatterChill;
        public bool IsLethal;
        public string ExactBadgeText;
        public string ReactionCallout;
        public bool Valid;
        public string InvalidReason;
    }

    public class CastReceipt
    {
        public string CasterName;
        public string SpellTitle;
        public WordId Word;
        public RuneId Rune;
        public Element PrimaryElement;
        public Element? SecondaryElement;
        public PairReaction Reaction;
        public int TotalPower;
        public bool Surged;
        public bool ShatteredChill;
        public bool GlassCracked;
        public int ChainCount;
        public List<string> Events = new List<string>();
    }

    public class PendingEcho
    {
        public WordId Word;
        public Element Primary;
        public Element? Secondary;
        public int Power;
        public int TargetEnemyIndex;
    }

    public class RewardBundle
    {
        public string Title;
        public string Subtitle;
        public WordCard Word;
        public GemDie Gem;
    }

    public static class CatalogInfo
    {
        public static PairReaction GetPairReaction(Element a, Element b)
        {
            if (a == b) return PairReaction.None;
            Element lo = (Element)Math.Min((int)a, (int)b);
            Element hi = (Element)Math.Max((int)a, (int)b);
            if (lo == Element.Fire && hi == Element.Frost) return PairReaction.ThermalShock;
            if (lo == Element.Fire && hi == Element.Verdure) return PairReaction.Wildfire;
            if (lo == Element.Fire && hi == Element.Void) return PairReaction.HellfireAsh;
            if (lo == Element.Fire && hi == Element.Radiance) return PairReaction.SolarForge;
            if (lo == Element.Frost && hi == Element.Verdure) return PairReaction.RimeBloom;
            if (lo == Element.Frost && hi == Element.Void) return PairReaction.Permafrost;
            if (lo == Element.Frost && hi == Element.Radiance) return PairReaction.PrismAegis;
            if (lo == Element.Verdure && hi == Element.Void) return PairReaction.Blight;
            if (lo == Element.Verdure && hi == Element.Radiance) return PairReaction.Overgrowth;
            if (lo == Element.Void && hi == Element.Radiance) return PairReaction.Eclipse;
            return PairReaction.None;
        }

        public static string ReactionName(PairReaction r)
        {
            switch (r)
            {
                case PairReaction.ThermalShock: return "Thermal Shock";
                case PairReaction.Wildfire: return "Wildfire";
                case PairReaction.HellfireAsh: return "Hellfire Ash";
                case PairReaction.SolarForge: return "Solar Forge";
                case PairReaction.RimeBloom: return "Rime Bloom";
                case PairReaction.Permafrost: return "Permafrost";
                case PairReaction.PrismAegis: return "Prism Aegis";
                case PairReaction.Blight: return "Blight";
                case PairReaction.Overgrowth: return "Overgrowth";
                case PairReaction.Eclipse: return "Eclipse";
                default: return string.Empty;
            }
        }

        public static string ReactionSummary(PairReaction r)
        {
            switch (r)
            {
                case PairReaction.ThermalShock: return "+8 Shatter dmg (+double vs Chilled)!";
                case PairReaction.Wildfire: return "+5 Burn to ALL enemies & draw +1 Word!";
                case PairReaction.HellfireAsh: return "Turns all enemy Ward into Burn + 6 dmg!";
                case PairReaction.SolarForge: return "Boosts ALL dice in your tray by +1 & cleanses 1 debuff!";
                case PairReaction.RimeBloom: return "+3 Chill to target & restores +5 HP!";
                case PairReaction.Permafrost: return "Doubles target Chill & Rot (+3 base Rot)!";
                case PairReaction.PrismAegis: return "+8 Ward & reflects 100% of blocked damage!";
                case PairReaction.Blight: return "6 piercing dmg + 4 escalating Rot!";
                case PairReaction.Overgrowth: return "Restores +6 HP & draws +1 Fresh Gemstone Die!";
                case PairReaction.Eclipse: return "8 piercing dmg, +6 HP, & +1 Free Reroll!";
                default: return string.Empty;
            }
        }

        public static string WordDescription(WordId word)
        {
            switch (word)
            {
                case WordId.Strike: return "Deal elemental damage + elemental rider.";
                case WordId.Ward: return "Gain Ward + elemental defensive boon.";
                case WordId.Cleave: return "Strike ALL enemies for 80% power + elemental rider.";
                case WordId.Siphon: return "Deal damage and heal for 50% of damage dealt.";
                case WordId.Hex: return "Inflict heavy Burn / Chill / Rot and draw +1 Word.";
                case WordId.Catalyze: return "Deal power/2 + DETONATE all Burn & Rot on target immediately!";
                case WordId.Amplify: return "Boost ALL remaining dice in your Tray by +2 (pushes dice into SURGE!).";
                case WordId.Transmute: return "Draw +2 Words, gain +1 Free Reroll & +Ward.";
                case WordId.Mirror: return "Gain Ward & clone your highest remaining Tray Die for this turn!";
                case WordId.Nova: return "2-DIE FINISHER: 1.5x combined power & triggers Pair Reaction TWICE!";
                default: return string.Empty;
            }
        }

        public static string EnchantDescription(DieEnchant e)
        {
            switch (e)
            {
                case DieEnchant.Glass: return "GLASS: x2 power! Cracks down 1 die tier if cast on a natural 1.";
                case DieEnchant.Loaded: return "LOADED: Always rolls at least half its faces (high floor!).";
                case DieEnchant.Growing: return "GROWING: Permanently gains +1 bonus every time it SURGEs!";
                case DieEnchant.Twin: return "TWIN: Returns an echo copy (value -2) back to your tray when cast!";
                case DieEnchant.Volatile: return "VOLATILE: Triggers GOLDEN SURGE on both max AND max-1!";
                default: return "Standard Gemstone Die. Upgrade or Enchant at the Arcane Forge!";
            }
        }

        public static string CardArtFor(WordId word, Element element, PairReaction reaction)
        {
            if (reaction != PairReaction.None)
            {
                switch (reaction)
                {
                    case PairReaction.ThermalShock: return "pressure-release";
                    case PairReaction.Wildfire: return "burning-briars";
                    case PairReaction.HellfireAsh: return "bloodfire";
                    case PairReaction.SolarForge: return "cleansing-flame";
                    case PairReaction.RimeBloom: return "cryobloom";
                    case PairReaction.Permafrost: return "permafrost-law";
                    case PairReaction.PrismAegis: return "crystal-ward";
                    case PairReaction.Blight: return "blight";
                    case PairReaction.Overgrowth: return "bloom";
                    case PairReaction.Eclipse: return "entropy-prism";
                }
            }

            if (word == WordId.Ward)
            {
                switch (element)
                {
                    case Element.Fire: return "flame-shield";
                    case Element.Frost: return "frost-armor";
                    case Element.Verdure: return "briar-crown";
                    case Element.Void: return "blood-ward";
                    case Element.Radiance: return "divine-aegis";
                }
            }

            if (word == WordId.Nova) return "firestorm-law";
            if (word == WordId.Amplify) return "banked-embers";
            if (word == WordId.Transmute) return "entropy-prism";
            if (word == WordId.Mirror) return "crystal-ward";
            if (word == WordId.Catalyze) return "ember-harvest";

            switch (element)
            {
                case Element.Fire: return word == WordId.Cleave ? "fireball" : "firebolt";
                case Element.Frost: return "cold-siphon";
                case Element.Verdure: return "briar-strike";
                case Element.Void: return "blood-price";
                case Element.Radiance: return "dawnfire";
                default: return "arcane-bolt";
            }
        }
    }
}
