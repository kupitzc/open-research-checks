using System;
using System.Collections.Generic;
using System.Linq;
using Magenesis.Core;

namespace Magenesis.Tests
{
    internal static class Program
    {
        private static int _passed = 0;

        private static void Check(bool cond, string label)
        {
            if (!cond) throw new Exception("FAILED: " + label);
            _passed++;
            Console.WriteLine("  [PASS] " + label);
        }

        private static int Main()
        {
            Console.WriteLine("=== Magenesis v0.5.0 Dice-Forged Alchemy Verification Suite ===");

            TestPairReactionCompleteness();
            TestAllFiveDieEnchantments();
            TestEngineWordsAmplifyTransmuteMirrorNova();
            TestThreeStatusCurvesAndChillShatter();
            TestExactPreviewMatchesCombatAndAlchemyChain();
            TestRelicSynergies();
            TestFullAct1ExpeditionAndForge();

            Console.WriteLine($"\nALL {_passed} CHECKS PASSED.");
            return 0;
        }

        private static void TestPairReactionCompleteness()
        {
            var seen = new HashSet<PairReaction>();
            for (int a = 0; a < 5; a++)
            {
                for (int b = a + 1; b < 5; b++)
                {
                    var r1 = CatalogInfo.GetPairReaction((Element)a, (Element)b);
                    var r2 = CatalogInfo.GetPairReaction((Element)b, (Element)a);
                    Check(r1 != PairReaction.None && r1 == r2, $"Symmetric pair reaction {(Element)a}+{(Element)b} -> {r1}");
                    seen.Add(r1);
                }
            }
            Check(seen.Count == 10, "All 10 unique two-element Pair Reactions mapped");
        }

        private static void TestAllFiveDieEnchantments()
        {
            // 1. Loaded: never rolls below half its faces
            var pLoaded = new Combatant("p", "Adept", "wizard", 70, true);
            var eLoaded = new Combatant("e", "Dummy", "rime-wisp", 200);
            var loadedMaster = new GemDie("g_load", "Loaded Topaz", Element.Radiance, 8, DieEnchant.Loaded);
            var engLoad = new CombatEngine(123, pLoaded, new[] { eLoaded }, new[] { new WordCard("w1", WordId.Ward) }, new[] { loadedMaster });
            bool allAtLeastHalf = true;
            for (int i = 0; i < 60; i++)
            {
                engLoad.EndPlayerTurn();
                if (engLoad.GemTray[0].RolledValue < 4) allAtLeastHalf = false;
            }
            Check(allAtLeastHalf, "Loaded d8 rolled >= 4 across 60 consecutive turns");

            // 2. Glass (x2 power, cracks down 1 tier on natural 1, synced to master pouch!)
            //    Growing (permanent +1 GrowthBonus on SURGE, synced to master pouch!)
            //    Twin (spawns ephemeral echo copy value -2 into tray!)
            //    Volatile (SURGEs on max-1!)
            var player = new Combatant("p", "Adept", "wizard", 70, true);
            var enemy = new Combatant("e", "Target", "boss-glass-regent", 200);
            var masterGlass = new GemDie("g_glass", "Glass Sapphire", Element.Frost, 8, DieEnchant.Glass);
            var masterGrow = new GemDie("g_grow", "Growing Emerald", Element.Verdure, 6, DieEnchant.Growing);
            var masterTwin = new GemDie("g_twin", "Twin Spinel", Element.Fire, 6, DieEnchant.Twin);
            var masterVol = new GemDie("g_vol", "Volatile Garnet", Element.Fire, 8, DieEnchant.Volatile);
            var words = new List<WordCard>
            {
                new WordCard("w1", WordId.Strike),
                new WordCard("w2", WordId.Strike),
                new WordCard("w3", WordId.Strike),
                new WordCard("w4", WordId.Ward)
            };
            var eng = new CombatEngine(55, player, new[] { enemy }, words, new[] { masterGlass, masterGrow, masterTwin, masterVol });

            // Verify Volatile SURGEs on max-1 (7 on d8)
            var tVol = eng.GemTray.First(g => g.InstanceId == "g_vol");
            tVol.RolledValue = 7;
            Check(tVol.IsRolledSurge(RuneId.None), "Volatile d8 triggers SURGE on max-1 (7)");

            // Verify Growing permanent +1 synced to master pouch on SURGE
            var tGrow = eng.GemTray.First(g => g.InstanceId == "g_grow");
            tGrow.RolledValue = 6;
            eng.CastPlayerSpell(eng.WordHand.First(w => w.Word == WordId.Strike), new List<GemDie> { tGrow });
            Check(masterGrow.GrowthBonus == 1, "Growing die permanently incremented master GrowthBonus (+1) on SURGE");

            // Verify Twin spawns ephemeral echo copy (value -2) into tray!
            var tTwin = eng.GemTray.First(g => g.InstanceId == "g_twin");
            tTwin.RolledValue = 5;
            var recTwin = eng.CastPlayerSpell(eng.WordHand.First(w => w.Word == WordId.Strike), new List<GemDie> { tTwin });
            var echoDie = eng.GemTray.FirstOrDefault(g => g.IsEphemeral);
            Check(echoDie != null && echoDie.RolledValue == 3 && recTwin.Events.Any(ev => ev.Contains("Twin")),
                "Twin die spawned ephemeral echo copy (value 5 -> 3) back into tray");

            // Verify Glass x2 power + cracks down d8 -> d6 on natural 1 synced to master pouch!
            var tGlass = eng.GemTray.First(g => g.InstanceId == "g_glass");
            tGlass.RolledValue = 5;
            Check(tGlass.ComputeContribution(RuneId.None) == 10, "Glass die doubles contribution (5 -> 10)");
            tGlass.RolledValue = 1;
            var recCrack = eng.CastPlayerSpell(eng.WordHand.First(w => w.Word == WordId.Ward), new List<GemDie> { tGlass });
            Check(recCrack.GlassCracked && masterGlass.Sides == 6,
                "Glass d8 cracked down 1 tier to d6 on natural 1 and synced to master pouch");

            // Verify ephemeral echo vanishes on next turn
            eng.EndPlayerTurn();
            Check(!eng.GemTray.Any(g => g.IsEphemeral), "Ephemeral Twin echo die cleared cleanly at next turn start");
        }

        private static void TestEngineWordsAmplifyTransmuteMirrorNova()
        {
            var player = new Combatant("p", "Alchemist", "wizard", 80, true);
            var enemy = new Combatant("e", "Boss", "boss-glass-regent", 250, false, true);
            var words = new List<WordCard>
            {
                new WordCard("w_amp", WordId.Amplify),
                new WordCard("w_trans", WordId.Transmute),
                new WordCard("w_mir", WordId.Mirror),
                new WordCard("w_nova", WordId.Nova),
                new WordCard("w_s1", WordId.Strike),
                new WordCard("w_s2", WordId.Ward),
                new WordCard("w_s3", WordId.Cleave)
            };
            var gems = new List<GemDie>
            {
                new GemDie("g1", "Ruby", Element.Fire, 6),
                new GemDie("g2", "Sapphire", Element.Frost, 6),
                new GemDie("g3", "Onyx", Element.Void, 6),
                new GemDie("g4", "Emerald", Element.Verdure, 6),
                new GemDie("g5", "Topaz", Element.Radiance, 6)
            };

            var eng = new CombatEngine(77, player, new[] { enemy }, words, gems, new[] { RelicId.AlchemistsMortar });

            // Ensure our 4 special words are in hand for deterministic testing
            foreach (var w in eng.WordDrawPile.ToList())
            {
                if (w.Word == WordId.Amplify || w.Word == WordId.Transmute || w.Word == WordId.Mirror || w.Word == WordId.Nova)
                {
                    eng.WordDrawPile.Remove(w);
                    eng.WordHand.Add(w);
                }
            }

            // 1. Amplify pushes a 4 on d6 into 6★ SURGE!
            var amp = eng.WordHand.First(w => w.Word == WordId.Amplify);
            var spendForAmp = eng.GemTray.First(g => g.Element == Element.Radiance);
            spendForAmp.RolledValue = 3; // non-surge -> +2 boost to all remaining tray dice
            var fireDie = eng.GemTray.First(g => g.Element == Element.Fire);
            fireDie.RolledValue = 4;
            Check(!fireDie.IsRolledSurge(), "Fire d6 rolled 4 is not SURGE before Amplify");
            eng.CastPlayerSpell(amp, new List<GemDie> { spendForAmp });
            Check(fireDie.DisplayedFace == 6 && fireDie.IsRolledSurge(),
                "Amplify boosted Fire d6 from 4 to 6★ SURGE!");

            // 2. Mirror clones highest tray die into ephemeral copy + grants Ward!
            var mir = eng.WordHand.First(w => w.Word == WordId.Mirror);
            var voidDie = eng.GemTray.First(g => g.Element == Element.Void);
            voidDie.RolledValue = 2;
            fireDie.RolledValue = 6; // highest face (6+2=8!)
            int countBeforeMirror = eng.GemTray.Count;
            eng.CastPlayerSpell(mir, new List<GemDie> { voidDie });
            Check(eng.GemTray.Count == countBeforeMirror && eng.GemTray.Any(g => g.IsEphemeral && g.Element == Element.Fire),
                "Mirror cloned highest tray die (Fire) as an ephemeral copy into tray");

            // 3. Transmute grants +1 Free Reroll, draws words & shifts GemTray[0] element!
            var trans = eng.WordHand.First(w => w.Word == WordId.Transmute);
            int rerollsBefore = eng.RerollsRemaining;
            var verdureDie = eng.GemTray.First(g => g.Element == Element.Verdure);
            eng.CastPlayerSpell(trans, new List<GemDie> { verdureDie });
            Check(eng.RerollsRemaining == rerollsBefore + 1 && eng.GemTray[0].Element == Element.Verdure,
                "Transmute granted +1 Free Reroll and shifted tray die element to Verdure");

            // 4. Nova requires 2 sockets, multiplies power 1.5x, AND fires Pair Reaction TWICE!
            var nova = eng.WordHand.First(w => w.Word == WordId.Nova);
            var frostDie = eng.GemTray[0];
            frostDie.Element = Element.Frost; frostDie.Sides = 6; frostDie.RolledValue = 4; frostDie.TurnTempBonus = 0;
            var fireEcho = eng.GemTray[1];
            fireEcho.Element = Element.Fire; fireEcho.Sides = 6; fireEcho.RolledValue = 4; fireEcho.TurnTempBonus = 0;

            var badPrev = SpellRules.BuildPreview(eng, nova, new List<GemDie> { fireEcho }, 0);
            Check(!badPrev.Valid, "Nova preview rejects single-die cast (requires 2 sockets)");

            enemy.Chill = 2;
            int hpBeforeNova = enemy.Hp;
            var goodPrev = SpellRules.BuildPreview(eng, nova, new List<GemDie> { fireEcho, frostDie }, 0);
            Check(goodPrev.Valid && goodPrev.Reaction == PairReaction.ThermalShock && goodPrev.WillShatterChill,
                "Nova + Fire + Frost previews Thermal Shock (x2!) + Chill Shatter x1.5");

            var recNova = eng.CastPlayerSpell(nova, new List<GemDie> { fireEcho, frostDie }, 0);
            int actualDmg = hpBeforeNova - enemy.Hp;
            Check(actualDmg == goodPrev.EstimatedDamage && recNova.Events.Count(ev => ev.Contains("Thermal Shock")) == 2,
                $"Nova triggered Thermal Shock TWICE with Alchemist's Mortar and matched exact preview damage ({actualDmg} == {goodPrev.EstimatedDamage})");
        }

        private static void TestThreeStatusCurvesAndChillShatter()
        {
            var player = new Combatant("p", "Adept", "wizard", 100, true);
            var enemy = new Combatant("e", "Target", "cinder-hound", 200);
            var words = new List<WordCard> { new WordCard("w1", WordId.Strike), new WordCard("w2", WordId.Catalyze) };
            var gems = new List<GemDie> { new GemDie("g1", "Ruby", Element.Fire, 6), new GemDie("g2", "Onyx", Element.Void, 6) };
            var eng = new CombatEngine(7, player, new[] { enemy }, words, gems);
            enemy.NextIntent = new EnemyIntent
            {
                Word = WordId.Strike,
                PrimaryElement = Element.Fire,
                PrimaryDieSides = 4,
                PrimaryRoll = 2,
                ExactMagnitude = 2,
                Description = "Attack 2 · Fire"
            };

            // Verify Burn halves (10 -> 5), Rot ignores Ward & escalates +2 (3 -> 5), Chill decays by 1 (3 -> 2)
            enemy.Ward = 4;
            enemy.Burn = 10; // 10 dmg -> 4 absorbed by Ward, 6 to HP; Burn becomes 5
            enemy.Rot = 3;   // 3 piercing dmg -> 3 to HP; Rot becomes 5
            enemy.Chill = 3; // becomes 2
            int hp0 = enemy.Hp;
            eng.EndPlayerTurn(); // note: enemy.Ward resets at enemy turn start before TickStatusesOn!
            Check(enemy.Burn == 5, $"Burn halved 10 -> 5 (got {enemy.Burn})");
            Check(enemy.Rot == 5, $"Rot escalated 3 -> 5 (+2/turn, got {enemy.Rot})");
            Check(enemy.Chill == 2, $"Chill decayed 3 -> 2 (got {enemy.Chill})");
            Check(hp0 - enemy.Hp == 13, $"Burn(10) + Rot(3) dealt 13 dmg (got {hp0 - enemy.Hp})");

            // Verify Chill triggers +50% SHATTER on next offensive hit and consumes 1 Chill!
            var strike = eng.WordHand.First(w => w.Word == WordId.Strike);
            var g = eng.GemTray[0];
            g.RolledValue = 4; // non-surge
            int hpBeforeHit = enemy.Hp;
            var prev = SpellRules.BuildPreview(eng, strike, new List<GemDie> { g }, 0);
            Check(prev.WillShatterChill && prev.EstimatedDamage == 6,
                $"Strike 4 vs Chilled target previews SHATTER x1.5 = 6 dmg (got {prev.EstimatedDamage})");
            var rec = eng.CastPlayerSpell(strike, new List<GemDie> { g }, 0);
            Check(rec.ShatteredChill && hpBeforeHit - enemy.Hp == 6 && enemy.Chill == 1,
                "Strike shattered Chill for 6 dmg and consumed 1 Chill (2 -> 1)");

            // Verify Catalyze detonates (Burn + Rot) * 2!
            var cat = eng.WordHand.First(w => w.Word == WordId.Catalyze);
            var g2 = eng.GemTray[0];
            g2.RolledValue = 4;
            enemy.Ward = 20; // Catalyze pierces Ward!
            var catPrev = SpellRules.BuildPreview(eng, cat, new List<GemDie> { g2 }, 0);
            int hpBeforeCat = enemy.Hp;
            eng.CastPlayerSpell(cat, new List<GemDie> { g2 }, 0);
            Check(hpBeforeCat - enemy.Hp == catPrev.EstimatedDamage && hpBeforeCat - enemy.Hp > 20,
                $"Catalyze pierced 20 Ward and detonated Burn+Rot matching exact preview ({hpBeforeCat - enemy.Hp} == {catPrev.EstimatedDamage})");
        }

        private static void TestExactPreviewMatchesCombatAndAlchemyChain()
        {
            var player = new Combatant("p", "Adept", "wizard", 60, true);
            var enemy = new Combatant("e", "Wisp", "rime-wisp", 50);
            var words = new List<WordCard>
            {
                new WordCard("w1", WordId.Strike),
                new WordCard("w2", WordId.Strike),
                new WordCard("w3", WordId.Ward)
            };
            var gems = new List<GemDie>
            {
                new GemDie("g1", "Garnet", Element.Fire, 6),
                new GemDie("g2", "Quartz", Element.Frost, 6),
                new GemDie("g3", "Onyx", Element.Void, 8),
                new GemDie("g4", "Emerald", Element.Verdure, 6),
                new GemDie("g5", "Topaz", Element.Radiance, 6)
            };

            var eng = new CombatEngine(101, player, new[] { enemy }, words, gems, new[] { RelicId.TwinHourglass });
            Check(eng.GemTray.All(g => g.RolledValue >= 1 && g.RolledValue <= g.Sides), "All 5 tray dice arrive pre-rolled at turn start");
            Check(enemy.NextIntent != null && enemy.NextIntent.PrimaryRoll >= 1, "Enemy intent arrives with rolled die face");
            Check(eng.RerollsRemaining == 1, "Player starts with 1 free Reroll");

            // Lock a die, verify it survives Reroll AND gains +2 TurnTempBonus next turn via TwinHourglass!
            var locked = eng.GemTray[0];
            locked.RolledValue = 3;
            eng.ToggleLockGem(locked);
            Check(locked.IsLocked && eng.RerollUnlockedTrayDice() && locked.RolledValue == 3,
                "Locked die keeps rolled face through Reroll");

            eng.EndPlayerTurn();
            Check(locked.IsLocked && locked.TurnTempBonus == 2 && locked.DisplayedFace == 5,
                "Twin Hourglass granted +2 power to locked die carried to next turn (3 -> 5)");

            // Verify Alchemy Chain bonus (+1 per spell already cast this turn) + Exact LETHAL detection!
            var w1 = eng.WordHand.First(w => w.Word == WordId.Ward);
            var gWard = eng.GemTray.First(g => g != locked);
            gWard.RolledValue = 2;
            eng.CastPlayerSpell(w1, new List<GemDie> { gWard });
            Check(eng.SpellsCastThisTurn == 1, "First cast incremented Alchemy Chain to 1");

            var strike = eng.WordHand.First(w => w.Word == WordId.Strike);
            // locked is Fire/Frost/etc d6 rolled 3 + 2 temp = 5, +1 chain = 6 exact!
            locked.RolledValue = 3; // DisplayedFace 5 (not surge on d6 since < 6)
            var prev = SpellRules.BuildPreview(eng, strike, new List<GemDie> { locked }, 0);
            enemy.Hp = prev.EstimatedDamage;
            prev = SpellRules.BuildPreview(eng, strike, new List<GemDie> { locked }, 0);
            Check(prev.IsLethal && prev.ExactPower == 6, $"Alchemy Chain +1 predicted exact power 6 and LETHAL ({prev.ExactPower})");

            var rec = eng.CastPlayerSpell(strike, new List<GemDie> { locked }, 0);
            Check(rec.ChainCount == 2 && !enemy.IsAlive, "Exact LETHAL strike killed enemy and recorded Chain x2");
        }

        private static void TestRelicSynergies()
        {
            // LoadedBrass + AetherAnvil + SurgeResonator + GlassCrown + CryoPrism
            var player = new Combatant("p", "Alchemist", "wizard", 70, true);
            var enemy = new Combatant("e", "Boss", "boss-glass-regent", 200, false, true);
            var words = new List<WordCard>
            {
                new WordCard("w1", WordId.Strike),
                new WordCard("w2", WordId.Ward),
                new WordCard("w3", WordId.Cleave),
                new WordCard("w4", WordId.Hex),
                new WordCard("w5", WordId.Siphon),
                new WordCard("w6", WordId.Amplify)
            };
            var gems = new List<GemDie>
            {
                new GemDie("g1", "Sapphire", Element.Frost, 6),
                new GemDie("g2", "Ruby", Element.Fire, 6),
                new GemDie("g3", "Emerald", Element.Verdure, 6),
                new GemDie("g4", "Onyx", Element.Void, 6),
                new GemDie("g5", "Topaz", Element.Radiance, 6)
            };

            var relics = new[] { RelicId.LoadedBrass, RelicId.AetherAnvil, RelicId.SurgeResonator, RelicId.GlassCrown, RelicId.CryoPrism };
            var eng = new CombatEngine(88, player, new[] { enemy }, words, gems, relics);

            Check(player.Ward >= 8 && eng.RerollsRemaining == 2, "Aether Anvil granted +8 starting Ward & 2 Rerolls");
            Check(eng.GemTray.All(g => g.RolledValue >= 3), "Loaded Brass prevented any 1 or 2 rolls in starting tray");

            // Force Frost SURGE strike -> GlassCrown (+4 power), SurgeResonator (+1 Word & +1 Reroll), CryoPrism (+4 Ward on Chill!)
            var frost = eng.GemTray.First(g => g.Element == Element.Frost);
            frost.RolledValue = 6;
            var strike = eng.WordHand.First(w => w.Word == WordId.Strike);
            int rerollsBefore = eng.RerollsRemaining;
            int wardBefore = player.Ward;
            var prev = SpellRules.BuildPreview(eng, strike, new List<GemDie> { frost }, 0);
            // 6 * 1.5 = 9 + 4 (GlassCrown) = 13!
            Check(prev.WillSurge && prev.ExactPower == 13, $"Glass Crown added +4 to SURGE power (expected 13, got {prev.ExactPower})");
            eng.CastPlayerSpell(strike, new List<GemDie> { frost }, 0);
            Check(eng.RerollsRemaining == rerollsBefore + 1, "Surge Resonator refunded +1 Free Reroll on SURGE");
            Check(player.Ward == wardBefore + 4, "Cryo Prism granted +4 Ward when Frost Strike applied Chill");
        }

        private static void TestFullAct1ExpeditionAndForge()
        {
            var map = ExpeditionMap.Generate(20261204);
            Check(map.Nodes.Count == 21, $"Generated 7-row branching map with 21 nodes (got {map.Nodes.Count})");
            Check(map.Nodes.Where(n => n.Row == 0).All(n => n.Available), "All Row-0 nodes start reachable");
            Check(map.Nodes.Where(n => n.Row < 6).All(n => n.NextNodeIds.Count >= 1), "Every non-boss node connects forward (zero dead ends)");
            var boss = map.Nodes.Single(n => n.Row == 6);
            Check(boss.Type == MapNodeType.Boss, "Row 6 apex node is Archmage Boss");

            // Check all 3 Wizard Origins start with enchanted d8s & starting Relics
            foreach (WizardOriginId origin in Enum.GetValues(typeof(WizardOriginId)))
            {
                var exp = new ExpeditionSession(9001 + (int)origin, origin);
                Check(exp.Relics.Count == 1 && exp.MasterGemPouch.Any(g => g.Sides == 8 && g.Enchant != DieEnchant.None),
                    $"Origin {origin} initializes signature enchanted d8 & Relic");
            }

            var run = new ExpeditionSession(4242, WizardOriginId.PyreWeaver);

            // Forge crafts: Polish all the way to d20 + Enchant + Inscribe Rune + Rest
            var gem = run.MasterGemPouch.First(g => g.Sides == 6);
            run.ForgePolishGem(gem); // 6 -> 8
            run.ForgePolishGem(gem); // 8 -> 10
            run.ForgePolishGem(gem); // 10 -> 12
            run.ForgePolishGem(gem); // 12 -> 20
            Check(gem.Sides == 20, "Arcane Forge polished d6 -> d8 -> d10 -> d12 -> d20");

            run.ForgeEnchantGem(gem, DieEnchant.Glass);
            Check(gem.Enchant == DieEnchant.Glass, "Arcane Forge enchanted die with GLASS");

            var plainWord = run.MasterWordDeck.First(w => w.Rune == RuneId.None);
            run.ForgeInscribeRune(plainWord, RuneId.Empower);
            Check(plainWord.Rune == RuneId.Empower && plainWord.MaxSockets == 3, "Arcane Forge inscribed Empower (3 sockets)");

            // Test all 3 Alchemy Events
            for (int eIdx = 0; eIdx < 3; eIdx++)
            {
                var ev = ExpeditionCatalog.BuildEvent(eIdx);
                Check(ev.Choices.Count == 3, $"Alchemy Event '{ev.Title}' offers 3 choices");
            }

            // Simulate Row-0 Skirmish AND Archmage Boss duel with dual-die intent!
            var row0Node = run.Map.Nodes.First(n => n.Available);
            Check(run.EnterNode(row0Node.Id) && run.Screen == RunScreen.Combat, "Entering Row-0 node starts Combat");

            // Jump to Archmage Boss and verify dual-die Rival/Boss intent + full combat termination
            var runBoss = run.Map.Nodes.Single(n => n.Row == 6);
            runBoss.Available = true;
            Check(run.EnterNode(runBoss.Id), "Entered Archmage Boss node");
            var bossEng = run.CurrentCombat;
            var bossEnemy = bossEng.Enemies[0];
            Check(bossEnemy.IsEliteOrBoss && bossEnemy.NextIntent != null && bossEnemy.NextIntent.SecondaryElement.HasValue,
                "Archmage Glass Regent Boss rolls a dual-die Pair Reaction intent!");

            int guard = 0;
            while (bossEng.State == Outcome.InProgress && guard < 30)
            {
                guard++;
                for (int casts = 0; casts < 3 && bossEng.State == Outcome.InProgress; casts++)
                {
                    if (bossEng.WordHand.Count == 0 || bossEng.GemTray.Count == 0) break;
                    var w = bossEng.WordHand.FirstOrDefault(x => bossEng.GemTray.Count >= x.MinSockets);
                    if (w == null) break;
                    int take = Math.Min(w.MaxSockets, Math.Max(w.MinSockets, Math.Min(2, bossEng.GemTray.Count)));
                    var useGems = bossEng.GemTray.Take(take).ToList();
                    bossEng.CastPlayerSpell(w, useGems, 0);
                }
                if (bossEng.State == Outcome.InProgress) bossEng.EndPlayerTurn();
            }
            Check(bossEng.State != Outcome.InProgress, $"Archmage Boss duel resolved cleanly in {guard} turns ({bossEng.State})");
        }
    }
}
