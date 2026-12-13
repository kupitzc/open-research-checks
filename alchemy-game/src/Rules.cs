using System;
using System.Collections.Generic;
using System.Linq;

namespace Magenesis.Core
{
    public static class SpellRules
    {
        public static CastPreview BuildPreview(
            CombatEngine engine,
            WordCard word,
            IReadOnlyList<GemDie> gems,
            int targetEnemyIndex)
        {
            var preview = new CastPreview();
            if (word == null)
            {
                preview.Valid = false;
                preview.InvalidReason = "Pick a Spell Card.";
                return preview;
            }
            if (gems == null || gems.Count < word.MinSockets)
            {
                preview.Valid = false;
                preview.InvalidReason = word.MinSockets == 2
                    ? "NOVA requires 2 Gemstone Dice!"
                    : "Drag or click 1–2 rolled Gemstone Dice.";
                return preview;
            }
            if (gems.Count > word.MaxSockets)
            {
                preview.Valid = false;
                preview.InvalidReason = $"This card holds at most {word.MaxSockets} dice.";
                return preview;
            }

            Element primary = gems[0].Element;
            Element? secondary = gems.Count >= 2 && gems[1].Element != primary ? (Element?)gems[1].Element : null;
            PairReaction reaction = secondary.HasValue ? CatalogInfo.GetPairReaction(primary, secondary.Value) : PairReaction.None;

            preview.PrimaryElement = primary;
            preview.SecondaryElement = secondary;
            preview.Reaction = reaction;
            preview.CardArtKey = CatalogInfo.CardArtFor(word.Word, primary, reaction);

            string elemName = reaction != PairReaction.None ? CatalogInfo.ReactionName(reaction) : primary.ToString();
            preview.SpellTitle = $"{elemName} {word.DisplayName}";

            // Exact deterministic power calculation from rolled Gemstone Dice!
            int total = 0;
            bool willSurge = false;
            for (int i = 0; i < gems.Count; i++)
            {
                total += gems[i].ComputeContribution(word.Rune);
                if (gems[i].IsRolledSurge(word.Rune)) willSurge = true;
            }

            if (word.Word == WordId.Nova)
                total = (int)Math.Ceiling(total * 1.5);

            // Alchemy Chain bonus (+1 power per previous spell cast this turn!)
            int chainBonus = engine != null ? engine.SpellsCastThisTurn : 0;
            total += chainBonus;

            if (engine != null && reaction != PairReaction.None && engine.ActiveRelics.Contains(RelicId.MycelialIdol))
                total += 2;

            if (willSurge)
            {
                double mult = word.Rune == RuneId.Surge ? 2.0 : 1.5;
                total = (int)Math.Ceiling(total * mult);
                if (engine != null && engine.ActiveRelics.Contains(RelicId.GlassCrown))
                    total += 4;
            }

            preview.ExactPower = total;
            preview.WillSurge = willSurge;

            Combatant target = null;
            if (engine != null && engine.Enemies.Count > 0)
            {
                target = (targetEnemyIndex >= 0 && targetEnemyIndex < engine.Enemies.Count && engine.Enemies[targetEnemyIndex].IsAlive)
                    ? engine.Enemies[targetEnemyIndex]
                    : engine.Enemies.FirstOrDefault(e => e.IsAlive);
            }

            int chillPenalty = engine != null ? engine.Player.Chill : 0;
            bool willShatter = false;
            int rawDmg = 0;

            switch (word.Word)
            {
                case WordId.Strike:
                case WordId.Siphon:
                case WordId.Nova:
                    rawDmg = Math.Max(1, total - chillPenalty);
                    break;
                case WordId.Cleave:
                    rawDmg = Math.Max(1, (int)Math.Ceiling(total * 0.80) - chillPenalty);
                    break;
                case WordId.Catalyze:
                    int statusBurst = target != null ? (target.Burn + target.Rot) * 2 : 0;
                    rawDmg = Math.Max(1, Math.Max(2, total / 2) + statusBurst - chillPenalty);
                    break;
            }

            // Frost Chill Shatter bonus (+50% on next offensive strike against Chilled foe!)
            if (rawDmg > 0 && target != null && target.Chill > 0)
            {
                willShatter = true;
                rawDmg = (int)Math.Ceiling(rawDmg * 1.5);
            }
            preview.WillShatterChill = willShatter;

            // Add Pair Reaction direct damage (x2 for NOVA, x1.5 with Alchemist's Mortar!)
            int reactionCount = word.Word == WordId.Nova && reaction != PairReaction.None ? 2 : 1;
            double mortarMult = (engine != null && engine.ActiveRelics.Contains(RelicId.AlchemistsMortar)) ? 1.5 : 1.0;
            int rDmg = 0;
            bool reactionPierces = false;
            if (reaction == PairReaction.ThermalShock)
                rDmg = (target != null && (target.Chill > 0 || willShatter)) ? 16 : 8;
            else if (reaction == PairReaction.HellfireAsh)
            {
                rDmg = 6;
                reactionPierces = true;
            }
            else if (reaction == PairReaction.Blight)
            {
                rDmg = 6;
                reactionPierces = true;
            }
            else if (reaction == PairReaction.Eclipse)
            {
                rDmg = 8;
                reactionPierces = true;
            }

            int totalReactionDmg = (int)Math.Ceiling(rDmg * mortarMult) * reactionCount;

            if (target != null && (rawDmg > 0 || totalReactionDmg > 0))
            {
                int remWard = target.Ward;
                bool mainPierces = word.Rune == RuneId.Pierce || word.Word == WordId.Catalyze;
                int mainEff = rawDmg;
                if (mainEff > 0 && !mainPierces && remWard > 0)
                {
                    int b = Math.Min(remWard, mainEff);
                    remWard -= b;
                    mainEff -= b;
                }
                int reactEff = totalReactionDmg;
                if (reactEff > 0 && !reactionPierces && remWard > 0)
                {
                    int b = Math.Min(remWard, reactEff);
                    remWard -= b;
                    reactEff -= b;
                }
                int eff = mainEff + reactEff;
                preview.EstimatedDamage = eff;
                preview.IsLethal = eff >= target.Hp;
            }

            string surgeTag = willSurge ? " ★SURGE" : "";
            string shatterTag = willShatter ? " [SHATTER x1.5]" : "";
            switch (word.Word)
            {
                case WordId.Strike:
                case WordId.Cleave:
                case WordId.Siphon:
                case WordId.Catalyze:
                case WordId.Nova:
                    preview.ExactBadgeText = $"{preview.EstimatedDamage} DMG{shatterTag}{surgeTag}";
                    break;
                case WordId.Ward:
                    preview.ExactBadgeText = $"+{total} WARD{surgeTag}";
                    break;
                case WordId.Hex:
                    preview.ExactBadgeText = $"+{total + 2} {StatusNameFor(primary)} & DRAW 1{surgeTag}";
                    break;
                case WordId.Amplify:
                    int boost = willSurge ? 3 : 2;
                    preview.ExactBadgeText = $"+{boost} TO ALL TRAY DICE!{surgeTag}";
                    break;
                case WordId.Transmute:
                    preview.ExactBadgeText = $"DRAW 2 · +1 REROLL · +{Math.Max(3, total / 2)} WARD{surgeTag}";
                    break;
                case WordId.Mirror:
                    preview.ExactBadgeText = $"CLONE BEST DIE · +{Math.Max(3, total / 2)} WARD{surgeTag}";
                    break;
            }

            if (reaction != PairReaction.None)
            {
                string twice = word.Word == WordId.Nova ? " (x2!)" : "";
                preview.ReactionCallout = $"{CatalogInfo.ReactionName(reaction)}{twice}: {CatalogInfo.ReactionSummary(reaction)}";
            }

            preview.Valid = true;
            return preview;
        }

        private static string StatusNameFor(Element e)
        {
            switch (e)
            {
                case Element.Fire: return "BURN";
                case Element.Frost: return "CHILL";
                case Element.Void: return "ROT";
                case Element.Verdure: return "HEAL/BURN";
                case Element.Radiance: return "WARD/CLEANSE";
                default: return "STATUS";
            }
        }

        public static string RuneHint(RuneId rune)
        {
            switch (rune)
            {
                case RuneId.Focus: return "+2 to every socketed die (pushes dice into SURGE!).";
                case RuneId.Surge: return "SURGE triggers on max OR max-1 and doubles power (x2.0)!";
                case RuneId.Echo: return "Repeats next turn at 60% power.";
                case RuneId.Fork: return "Single-target attacks hit ALL enemies!";
                case RuneId.Empower: return "Unlocks an extra Gemstone Die socket!";
                case RuneId.Pierce: return "Ignores enemy Ward completely.";
                default: return string.Empty;
            }
        }
    }
}
