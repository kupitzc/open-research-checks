using System;
using System.Collections.Generic;
using System.Linq;

namespace Magenesis.Core
{
    public class CombatEngine
    {
        public const int MaxGemTray = 5;
        public const int HandDrawCount = 5;

        public readonly Random Rng;
        public readonly HashSet<RelicId> ActiveRelics = new HashSet<RelicId>();
        private bool _flintUsedThisCombat;

        public Combatant Player { get; private set; }
        public readonly List<Combatant> Enemies = new List<Combatant>();

        public readonly List<WordCard> WordDrawPile = new List<WordCard>();
        public readonly List<WordCard> WordHand = new List<WordCard>();
        public readonly List<WordCard> WordDiscardPile = new List<WordCard>();

        public readonly List<GemDie> GemPouch = new List<GemDie>();
        public readonly List<GemDie> GemTray = new List<GemDie>(); // Persistent rolled Gemstone Dice!
        public readonly List<GemDie> GemSpent = new List<GemDie>();

        // References back to master dice so Growing & Glass Crack persist across the expedition!
        private readonly Dictionary<string, GemDie> _masterGemLookup = new Dictionary<string, GemDie>();

        public readonly List<PendingEcho> PendingEchoes = new List<PendingEcho>();
        public int TurnNumber { get; private set; }
        public int RerollsRemaining { get; private set; }
        public int SpellsCastThisTurn { get; private set; }
        public Outcome State { get; private set; }
        public CastReceipt LastReceipt { get; private set; }

        public CombatEngine(
            int seed,
            Combatant player,
            IEnumerable<Combatant> enemies,
            IEnumerable<WordCard> wordDeck,
            IEnumerable<GemDie> gemDeck,
            IEnumerable<RelicId> relics = null)
        {
            Rng = new Random(seed);
            if (relics != null)
            {
                foreach (var r in relics) ActiveRelics.Add(r);
            }

            Player = player;
            Enemies.AddRange(enemies);

            foreach (var w in wordDeck) WordDrawPile.Add(w.Clone());
            foreach (var g in gemDeck)
            {
                _masterGemLookup[g.InstanceId] = g;
                GemPouch.Add(g.Clone());
            }
            Shuffle(WordDrawPile);
            Shuffle(GemPouch);

            StartPlayerTurn();
            if (ActiveRelics.Contains(RelicId.AetherAnvil))
                Player.Ward += 8;
        }

        public void StartPlayerTurn()
        {
            if (State != Outcome.InProgress) return;
            TurnNumber++;
            SpellsCastThisTurn = 0;
            RerollsRemaining = ActiveRelics.Contains(RelicId.AetherAnvil) ? 2 : 1;
            Player.Ward = 0;
            Player.ReflectPercent = 0;

            TickStatusesOn(Player);
            if (CheckOutcome()) return;

            // Remove ephemeral copies from previous turn; grant Twin Hourglass bonus to carried locked dice!
            GemTray.RemoveAll(g => g.IsEphemeral);
            foreach (var g in GemTray)
            {
                g.TurnTempBonus = (g.IsLocked && ActiveRelics.Contains(RelicId.TwinHourglass)) ? 2 : 0;
            }
            RefillGemTray(MaxGemTray);
            RollTrayDice(onlyUnlocked: true);

            DrawWords(HandDrawCount);

            if (PendingEchoes.Count > 0)
            {
                var echoes = new List<PendingEcho>(PendingEchoes);
                PendingEchoes.Clear();
                foreach (var echo in echoes)
                {
                    if (CheckOutcome()) break;
                    ResolveEcho(echo);
                }
            }

            foreach (var enemy in Enemies)
            {
                if (enemy.IsAlive)
                    enemy.NextIntent = ChooseEnemyIntent(enemy);
            }

            CheckOutcome();
        }

        public bool ToggleLockGem(GemDie gem)
        {
            if (gem == null || !GemTray.Contains(gem)) return false;
            gem.IsLocked = !gem.IsLocked;
            return gem.IsLocked;
        }

        public bool RerollUnlockedTrayDice()
        {
            if (State != Outcome.InProgress || RerollsRemaining <= 0) return false;
            if (!GemTray.Any(g => !g.IsLocked)) return false;
            RerollsRemaining--;
            RollTrayDice(onlyUnlocked: true);
            return true;
        }

        private void RollTrayDice(bool onlyUnlocked)
        {
            foreach (var g in GemTray)
            {
                if (onlyUnlocked && g.IsLocked && g.RolledValue > 0) continue;
                g.RolledValue = RollGemValue(g);
            }
        }

        private int RollGemValue(GemDie g)
        {
            int minFace = g.Enchant == DieEnchant.Loaded ? Math.Max(2, g.Sides / 2) : 1;
            int roll = Rng.Next(minFace, g.Sides + 1);
            if (roll <= 2 && ActiveRelics.Contains(RelicId.LoadedBrass))
                roll = Math.Min(g.Sides, 4);
            return roll;
        }

        public CastReceipt CastPlayerSpell(WordCard word, List<GemDie> gems, int targetEnemyIndex = 0)
        {
            if (State != Outcome.InProgress) throw new InvalidOperationException("Combat ended.");
            var preview = SpellRules.BuildPreview(this, word, gems, targetEnemyIndex);
            if (!preview.Valid) throw new InvalidOperationException(preview.InvalidReason);
            if (!WordHand.Contains(word)) throw new InvalidOperationException("Word not in hand.");
            foreach (var g in gems)
                if (!GemTray.Contains(g)) throw new InvalidOperationException("Gem not in tray.");

            WordHand.Remove(word);
            WordDiscardPile.Add(word);

            // Snapshot & spend gems (handle Growing, Twin, and Glass cracking!)
            var twinsToSpawn = new List<GemDie>();
            bool glassCracked = false;

            foreach (var g in gems)
            {
                bool gSurged = g.IsRolledSurge(word.Rune);
                int rawRoll = g.RolledValue;

                // Growing Enchant: PERMANENT +1 GrowthBonus across the entire expedition on SURGE!
                if (gSurged && g.Enchant == DieEnchant.Growing)
                {
                    g.GrowthBonus++;
                    if (_masterGemLookup.TryGetValue(g.InstanceId, out var masterG))
                        masterG.GrowthBonus++;
                }

                // Glass Enchant: x2 power, cracks down 1 die tier if cast on natural 1!
                if (g.Enchant == DieEnchant.Glass && rawRoll == 1 && g.Sides > 4)
                {
                    glassCracked = true;
                    g.Sides = StepDownDie(g.Sides);
                    if (_masterGemLookup.TryGetValue(g.InstanceId, out var masterG))
                        masterG.Sides = g.Sides;
                }

                // Twin Enchant: returns an ephemeral echo copy (value -2, min 1) straight to tray!
                if (g.Enchant == DieEnchant.Twin && !g.IsEphemeral)
                {
                    var echo = new GemDie(g.InstanceId + "_twin_" + SpellsCastThisTurn, g.SpecimenName + " Echo", g.Element, g.Sides, DieEnchant.None)
                    {
                        RolledValue = Math.Max(1, rawRoll - 2),
                        IsEphemeral = true
                    };
                    twinsToSpawn.Add(echo);
                }

                GemTray.Remove(g);
                if (!g.IsEphemeral)
                {
                    g.IsLocked = false;
                    g.RolledValue = 0;
                    g.TurnTempBonus = 0;
                    GemSpent.Add(g);
                }
            }

            foreach (var twin in twinsToSpawn)
            {
                if (GemTray.Count < 7) GemTray.Add(twin);
            }

            int power = preview.ExactPower;
            bool surged = preview.WillSurge;
            Element primary = preview.PrimaryElement;
            Element? secondary = preview.SecondaryElement;
            PairReaction reaction = preview.Reaction;

            SpellsCastThisTurn++;

            var receipt = new CastReceipt
            {
                CasterName = Player.Name,
                SpellTitle = preview.SpellTitle,
                Word = word.Word,
                Rune = word.Rune,
                PrimaryElement = primary,
                SecondaryElement = secondary,
                Reaction = reaction,
                TotalPower = power,
                Surged = surged,
                GlassCracked = glassCracked,
                ChainCount = SpellsCastThisTurn
            };

            if (glassCracked) receipt.Events.Add("Glass die cracked down 1 tier!");
            if (twinsToSpawn.Count > 0) receipt.Events.Add("Twin echoed back into tray!");

            if (surged && ActiveRelics.Contains(RelicId.SurgeResonator))
            {
                DrawWords(1);
                RerollsRemaining++;
                receipt.Events.Add("Surge Resonator: +1 Word & +1 Reroll!");
            }

            if (!_flintUsedThisCombat && ActiveRelics.Contains(RelicId.PyromancersFlint)
                && (primary == Element.Fire || secondary == Element.Fire))
            {
                _flintUsedThisCombat = true;
                foreach (var e in Enemies.Where(x => x.IsAlive)) e.Burn += 4;
                receipt.Events.Add("Pyromancer's Flint: +4 Burn to all!");
            }

            var targetEnemy = ResolveLivingEnemy(targetEnemyIndex);

            ResolveWordEffect(Player, word.Word, word.Rune, primary, power, surged, targetEnemy, receipt);

            // Resolve Pair Reaction (TWICE for NOVA!)
            if (reaction != PairReaction.None)
            {
                int times = word.Word == WordId.Nova ? 2 : 1;
                for (int t = 0; t < times; t++)
                    ResolvePairReaction(Player, targetEnemy, reaction, receipt);
                if (ActiveRelics.Contains(RelicId.MycelialIdol))
                    Heal(Player, 3, receipt.Events);
            }

            if (word.Rune == RuneId.Echo)
            {
                PendingEchoes.Add(new PendingEcho
                {
                    Word = word.Word,
                    Primary = primary,
                    Secondary = secondary,
                    Power = Math.Max(2, (int)Math.Ceiling(power * 0.6)),
                    TargetEnemyIndex = targetEnemy != null ? Enemies.IndexOf(targetEnemy) : 0
                });
                receipt.Events.Add("Echo queued for next turn!");
            }

            LastReceipt = receipt;
            CheckOutcome();
            return receipt;
        }

        public void EndPlayerTurn() => EndPlayerTurnWithReceipts();

        public List<CastReceipt> EndPlayerTurnWithReceipts()
        {
            var receipts = new List<CastReceipt>();
            if (State != Outcome.InProgress) return receipts;

            WordDiscardPile.AddRange(WordHand);
            WordHand.Clear();

            foreach (var enemy in Enemies)
            {
                if (!enemy.IsAlive) continue;
                enemy.Ward = 0;
                enemy.ReflectPercent = 0;
                TickStatusesOn(enemy);
                if (!enemy.IsAlive || CheckOutcome()) continue;

                var rec = ExecuteEnemyIntent(enemy);
                if (rec != null) receipts.Add(rec);
                if (CheckOutcome()) return receipts;
            }

            StartPlayerTurn();
            return receipts;
        }

        private void ResolveWordEffect(
            Combatant caster,
            WordId word,
            RuneId rune,
            Element primary,
            int power,
            bool surged,
            Combatant targetEnemy,
            CastReceipt receipt)
        {
            bool pierce = rune == RuneId.Pierce;
            bool forkAll = rune == RuneId.Fork;

            switch (word)
            {
                case WordId.Strike:
                case WordId.Nova:
                {
                    var targets = GetTargets(caster, targetEnemy, forkAll);
                    foreach (var t in targets)
                    {
                        DealAttackDamage(caster, t, power, pierce, receipt);
                        ApplyElementalRider(caster, t, primary, Math.Max(2, power / 3), surged, receipt.Events);
                    }
                    break;
                }
                case WordId.Cleave:
                {
                    int dmg = Math.Max(1, (int)Math.Ceiling(power * 0.80));
                    var targets = caster.IsPlayer ? Enemies.Where(e => e.IsAlive).ToList() : new List<Combatant> { Player };
                    foreach (var t in targets)
                    {
                        DealAttackDamage(caster, t, dmg, pierce, receipt);
                        ApplyElementalRider(caster, t, primary, Math.Max(2, power / 4), surged, receipt.Events);
                    }
                    break;
                }
                case WordId.Siphon:
                {
                    var targets = GetTargets(caster, targetEnemy, forkAll);
                    foreach (var t in targets)
                    {
                        int dealt = DealAttackDamage(caster, t, power, pierce, receipt);
                        Heal(caster, Math.Max(2, dealt / 2), receipt.Events);
                    }
                    break;
                }
                case WordId.Ward:
                {
                    caster.Ward += power;
                    receipt.Events.Add($"+{power} Ward.");
                    if (primary == Element.Frost && targetEnemy != null && caster.IsPlayer)
                        ApplyChill(caster, targetEnemy, 2, receipt.Events);
                    else if (primary == Element.Verdure)
                        Heal(caster, Math.Max(2, power / 3), receipt.Events);
                    else if (primary == Element.Radiance)
                        CleanseOne(caster, receipt.Events);
                    else if (primary == Element.Fire && targetEnemy != null && caster.IsPlayer)
                        targetEnemy.Burn += 3;
                    break;
                }
                case WordId.Hex:
                {
                    var targets = GetTargets(caster, targetEnemy, forkAll);
                    foreach (var t in targets)
                        ApplyElementalRider(caster, t, primary, power + 2, surged, receipt.Events);
                    if (caster.IsPlayer) DrawWords(1);
                    break;
                }
                case WordId.Catalyze:
                {
                    var targets = GetTargets(caster, targetEnemy, forkAll);
                    foreach (var t in targets)
                    {
                        int burst = Math.Max(2, power / 2) + (t.Burn + t.Rot) * 2;
                        DealAttackDamage(caster, t, burst, true, receipt);
                    }
                    break;
                }
                case WordId.Amplify:
                {
                    int boost = surged ? 3 : 2;
                    if (caster.IsPlayer)
                    {
                        foreach (var g in GemTray) g.TurnTempBonus += boost;
                        receipt.Events.Add($"Amplified ALL Tray Dice by +{boost}!");
                    }
                    else
                    {
                        caster.Ward += power;
                    }
                    break;
                }
                case WordId.Transmute:
                {
                    if (caster.IsPlayer)
                    {
                        DrawWords(2);
                        RerollsRemaining++;
                        caster.Ward += Math.Max(3, power / 2);
                        if (GemTray.Count > 0)
                            GemTray[0].Element = primary;
                        receipt.Events.Add("Transmuted: +2 Words, +1 Reroll & Ward!");
                    }
                    break;
                }
                case WordId.Mirror:
                {
                    caster.Ward += Math.Max(3, power / 2);
                    if (caster.IsPlayer && GemTray.Count > 0 && GemTray.Count < 7)
                    {
                        var best = GemTray.OrderByDescending(g => g.DisplayedFace).First();
                        var clone = best.Clone();
                        clone.InstanceId = best.InstanceId + "_mir_" + SpellsCastThisTurn;
                        clone.IsEphemeral = true;
                        clone.IsLocked = false;
                        GemTray.Add(clone);
                        receipt.Events.Add($"Mirrored {best.Element} ({best.DisplayedFace}) into tray!");
                    }
                    break;
                }
            }
        }

        private void ResolvePairReaction(Combatant caster, Combatant targetEnemy, PairReaction reaction, CastReceipt receipt)
        {
            var t = caster.IsPlayer ? targetEnemy : Player;
            double mult = (caster.IsPlayer && ActiveRelics.Contains(RelicId.AlchemistsMortar)) ? 1.5 : 1.0;
            int S(int v) => (int)Math.Ceiling(v * mult);

            switch (reaction)
            {
                case PairReaction.ThermalShock:
                    if (t != null)
                    {
                        int bonus = (t.Chill > 0 || receipt.ShatteredChill) ? S(16) : S(8);
                        ApplyDirectDamage(t, bonus, false, receipt.Events, "Thermal Shock");
                    }
                    break;
                case PairReaction.Wildfire:
                    if (caster.IsPlayer)
                    {
                        foreach (var e in Enemies.Where(x => x.IsAlive)) e.Burn += S(5);
                        DrawWords(1);
                    }
                    else Player.Burn += 5;
                    receipt.Events.Add("Wildfire +Burn & Draw!");
                    break;
                case PairReaction.HellfireAsh:
                    if (t != null)
                    {
                        if (t.Ward > 0) { t.Burn += t.Ward; t.Ward = 0; }
                        ApplyDirectDamage(t, S(6), true, receipt.Events, "Hellfire Ash");
                    }
                    break;
                case PairReaction.SolarForge:
                    if (caster.IsPlayer)
                        foreach (var g in GemTray) g.TurnTempBonus += 1;
                    CleanseOne(caster, receipt.Events);
                    receipt.Events.Add("Solar Forge: +1 to all Tray Dice!");
                    break;
                case PairReaction.RimeBloom:
                    if (t != null) ApplyChill(caster, t, S(3), receipt.Events);
                    Heal(caster, S(5), receipt.Events);
                    break;
                case PairReaction.Permafrost:
                    if (t != null)
                    {
                        t.Chill = Math.Max(t.Chill * 2, 3);
                        t.Rot = Math.Max(t.Rot * 2, 3);
                        receipt.Events.Add("Permafrost doubled Chill & Rot!");
                    }
                    break;
                case PairReaction.PrismAegis:
                    caster.Ward += S(8);
                    caster.ReflectPercent = 100;
                    receipt.Events.Add($"Prism Aegis +{S(8)} Ward & 100% Reflect!");
                    break;
                case PairReaction.Blight:
                    if (t != null)
                    {
                        ApplyDirectDamage(t, S(6), true, receipt.Events, "Blight");
                        t.Rot += S(4);
                    }
                    break;
                case PairReaction.Overgrowth:
                    Heal(caster, S(6), receipt.Events);
                    if (caster.IsPlayer) RefillGemTray(Math.Min(6, GemTray.Count + 1));
                    receipt.Events.Add("Overgrowth: +HP & +1 Fresh Die!");
                    break;
                case PairReaction.Eclipse:
                    if (t != null) ApplyDirectDamage(t, S(8), true, receipt.Events, "Eclipse");
                    Heal(caster, S(6), receipt.Events);
                    if (caster.IsPlayer) RerollsRemaining++;
                    receipt.Events.Add("Eclipse: Piercing Siphon & +1 Reroll!");
                    break;
            }
        }

        private void ApplyElementalRider(Combatant caster, Combatant target, Element element, int amount, bool surged, List<string> events)
        {
            if (target == null || !target.IsAlive) return;
            int scaled = surged ? amount + 2 : amount;
            switch (element)
            {
                case Element.Fire:
                    target.Burn += scaled;
                    events.Add($"+{scaled} Burn.");
                    break;
                case Element.Frost:
                    ApplyChill(caster, target, Math.Max(1, scaled / 2), events);
                    break;
                case Element.Verdure:
                    Heal(caster, Math.Max(2, scaled / 2), events);
                    break;
                case Element.Void:
                    target.Rot += Math.Max(2, scaled / 2);
                    events.Add($"+{Math.Max(2, scaled / 2)} Rot.");
                    break;
                case Element.Radiance:
                    caster.Ward += Math.Max(2, scaled / 2);
                    events.Add($"+{Math.Max(2, scaled / 2)} Halo Ward.");
                    break;
            }
        }

        private void ApplyChill(Combatant caster, Combatant target, int amount, List<string> events)
        {
            target.Chill += amount;
            events.Add($"+{amount} Chill.");
            if (caster.IsPlayer && ActiveRelics.Contains(RelicId.CryoPrism))
                caster.Ward += 4;
        }

        private int DealAttackDamage(Combatant attacker, Combatant defender, int amount, bool pierce, CastReceipt receipt)
        {
            if (defender == null || !defender.IsAlive) return 0;
            int adjusted = Math.Max(1, amount - attacker.Chill);

            // SHATTER! Hitting a Chilled target deals +50% damage and consumes 1 Chill!
            if (defender.Chill > 0)
            {
                adjusted = (int)Math.Ceiling(adjusted * 1.5);
                defender.Chill = Math.Max(0, defender.Chill - 1);
                receipt.ShatteredChill = true;
                receipt.Events.Add("SHATTER x1.5!");
            }

            int blocked = 0;
            if (!pierce && defender.Ward > 0)
            {
                blocked = Math.Min(defender.Ward, adjusted);
                defender.Ward -= blocked;
                adjusted -= blocked;
                if (blocked > 0 && defender.ReflectPercent > 0)
                {
                    int refl = Math.Max(1, blocked * defender.ReflectPercent / 100);
                    ApplyDirectDamage(attacker, refl, true, receipt.Events, "Prism Reflect");
                }
            }

            if (adjusted > 0)
            {
                bool wasAlive = defender.IsAlive;
                defender.Hp = Math.Max(0, defender.Hp - adjusted);
                receipt.Events.Add($"{adjusted} dmg to {defender.Name}.");
                if (wasAlive && !defender.IsAlive && attacker.IsPlayer && ActiveRelics.Contains(RelicId.SiphonChalice))
                {
                    Heal(Player, 5, receipt.Events);
                    RefillGemTray(Math.Min(6, GemTray.Count + 1));
                }
            }
            return adjusted;
        }

        private void ApplyDirectDamage(Combatant target, int amount, bool ignoreWard, List<string> events, string source)
        {
            if (target == null || !target.IsAlive || amount <= 0) return;
            int dmg = amount;
            if (!ignoreWard && target.Ward > 0)
            {
                int b = Math.Min(target.Ward, dmg);
                target.Ward -= b;
                dmg -= b;
            }
            if (dmg > 0)
            {
                target.Hp = Math.Max(0, target.Hp - dmg);
                events.Add($"{source} {dmg}.");
            }
        }

        private void Heal(Combatant c, int amount, List<string> events)
        {
            if (!c.IsAlive || amount <= 0) return;
            int actual = Math.Min(c.MaxHp - c.Hp, amount);
            c.Hp += actual;
            if (actual > 0) events.Add($"+{actual} HP.");
        }

        private void CleanseOne(Combatant c, List<string> events)
        {
            if (c.Rot > 0) { c.Rot = 0; events.Add("Cleansed Rot."); }
            else if (c.Burn > 0) { c.Burn = 0; events.Add("Cleansed Burn."); }
            else if (c.Chill > 0) { c.Chill = 0; events.Add("Cleansed Chill."); }
        }

        private void TickStatusesOn(Combatant c)
        {
            var ev = new List<string>();
            if (c.Burn > 0)
            {
                int dmg = c.Burn;
                c.Burn /= 2;
                ApplyDirectDamage(c, dmg, false, ev, "Burn");
            }
            if (c.IsAlive && c.Rot > 0)
            {
                ApplyDirectDamage(c, c.Rot, true, ev, "Rot");
                c.Rot += 2; // Escalates menacingly!
            }
            if (c.Chill > 0) c.Chill = Math.Max(0, c.Chill - 1);
        }

        private void ResolveEcho(PendingEcho echo)
        {
            var rec = new CastReceipt
            {
                CasterName = Player.Name,
                SpellTitle = $"Echo {echo.Word}",
                Word = echo.Word,
                PrimaryElement = echo.Primary,
                SecondaryElement = echo.Secondary,
                TotalPower = echo.Power
            };
            ResolveWordEffect(Player, echo.Word, RuneId.None, echo.Primary, echo.Power, false, ResolveLivingEnemy(echo.TargetEnemyIndex), rec);
        }

        private EnemyIntent ChooseEnemyIntent(Combatant enemy)
        {
            int cycle = (TurnNumber + Math.Abs(enemy.Id.GetHashCode())) % 3;
            WordId word = cycle == 1 ? WordId.Ward : (cycle == 2 ? WordId.Hex : WordId.Strike);
            Element pElem = Element.Fire;
            Element? sElem = null;
            int sides1 = enemy.IsEliteOrBoss ? 8 : 6;
            int sides2 = 6;

            if (enemy.ArtKey.Contains("glass-regent"))
            {
                pElem = cycle == 0 ? Element.Frost : Element.Void;
                sElem = cycle == 0 ? Element.Void : Element.Frost;
                word = cycle == 1 ? WordId.Ward : WordId.Strike;
            }
            else if (enemy.ArtKey.Contains("ashbound"))
            {
                pElem = Element.Fire;
                sElem = cycle == 0 ? Element.Void : (Element?)null;
                word = WordId.Strike;
            }
            else if (enemy.ArtKey.Contains("briar"))
            {
                pElem = Element.Verdure;
                sElem = cycle == 2 ? Element.Void : (Element?)null;
            }
            else if (enemy.ArtKey.Contains("rime")) pElem = Element.Frost;
            else if (enemy.ArtKey.Contains("thorn")) pElem = Element.Verdure;
            else if (enemy.ArtKey.Contains("zombie") || enemy.ArtKey.Contains("grave")) pElem = Element.Void;
            else if (enemy.ArtKey.Contains("spirit")) pElem = Element.Radiance;

            int r1 = Rng.Next(1, sides1 + 1);
            int r2 = sElem.HasValue ? Rng.Next(1, sides2 + 1) : 0;
            bool surged = r1 == sides1 || (sElem.HasValue && r2 == sides2);
            int mag = r1 + r2;
            if (surged) mag = (int)Math.Ceiling(mag * 1.5);
            PairReaction react = sElem.HasValue ? CatalogInfo.GetPairReaction(pElem, sElem.Value) : PairReaction.None;

            string verb = word == WordId.Ward ? $"Ward +{mag}" : (word == WordId.Hex ? $"Hex {mag}" : $"Attack {mag}");
            string elemStr = react != PairReaction.None ? CatalogInfo.ReactionName(react) : pElem.ToString();
            return new EnemyIntent
            {
                Word = word,
                PrimaryElement = pElem,
                SecondaryElement = sElem,
                Reaction = react,
                PrimaryDieSides = sides1,
                PrimaryRoll = r1,
                SecondaryDieSides = sides2,
                SecondaryRoll = r2,
                Surged = surged,
                ExactMagnitude = mag,
                Description = $"{verb}{(surged ? "★" : "")} · {elemStr}"
            };
        }

        private CastReceipt ExecuteEnemyIntent(Combatant enemy)
        {
            var intent = enemy.NextIntent ?? ChooseEnemyIntent(enemy);
            var rec = new CastReceipt
            {
                CasterName = enemy.Name,
                SpellTitle = intent.Description,
                Word = intent.Word,
                PrimaryElement = intent.PrimaryElement,
                SecondaryElement = intent.SecondaryElement,
                Reaction = intent.Reaction,
                TotalPower = intent.ExactMagnitude,
                Surged = intent.Surged
            };

            ResolveWordEffect(enemy, intent.Word, RuneId.None, intent.PrimaryElement, intent.ExactMagnitude, intent.Surged, Player, rec);
            if (intent.Reaction != PairReaction.None)
                ResolvePairReaction(enemy, Player, intent.Reaction, rec);
            return rec;
        }

        private List<Combatant> GetTargets(Combatant caster, Combatant primary, bool all)
        {
            if (!caster.IsPlayer) return Player.IsAlive ? new List<Combatant> { Player } : new List<Combatant>();
            if (all) return Enemies.Where(e => e.IsAlive).ToList();
            return (primary != null && primary.IsAlive) ? new List<Combatant> { primary } : new List<Combatant>();
        }

        private Combatant ResolveLivingEnemy(int idx)
        {
            if (idx >= 0 && idx < Enemies.Count && Enemies[idx].IsAlive) return Enemies[idx];
            return Enemies.FirstOrDefault(e => e.IsAlive);
        }

        private void DrawWords(int count)
        {
            for (int i = 0; i < count; i++)
            {
                if (WordHand.Count >= 8) break;
                if (WordDrawPile.Count == 0)
                {
                    if (WordDiscardPile.Count == 0) break;
                    WordDrawPile.AddRange(WordDiscardPile);
                    WordDiscardPile.Clear();
                    Shuffle(WordDrawPile);
                }
                var top = WordDrawPile[0];
                WordDrawPile.RemoveAt(0);
                WordHand.Add(top);
            }
        }

        private void RefillGemTray(int target)
        {
            while (GemTray.Count < target)
            {
                if (GemPouch.Count == 0)
                {
                    if (GemSpent.Count == 0) break;
                    GemPouch.AddRange(GemSpent);
                    GemSpent.Clear();
                    Shuffle(GemPouch);
                }
                var g = GemPouch[0];
                GemPouch.RemoveAt(0);
                g.IsLocked = false;
                g.TurnTempBonus = 0;
                g.RolledValue = RollGemValue(g);
                GemTray.Add(g);
            }
        }

        private static int StepDownDie(int sides)
        {
            if (sides >= 20) return 12;
            if (sides >= 12) return 10;
            if (sides >= 10) return 8;
            if (sides >= 8) return 6;
            return 4;
        }

        private bool CheckOutcome()
        {
            if (!Player.IsAlive) { State = Outcome.Defeat; return true; }
            if (Enemies.All(e => !e.IsAlive)) { State = Outcome.Victory; return true; }
            return false;
        }

        private void Shuffle<T>(List<T> list)
        {
            for (int i = list.Count - 1; i > 0; i--)
            {
                int j = Rng.Next(i + 1);
                var tmp = list[i]; list[i] = list[j]; list[j] = tmp;
            }
        }
    }
}
