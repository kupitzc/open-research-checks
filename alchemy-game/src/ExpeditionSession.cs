using System;
using System.Collections.Generic;
using System.Linq;

namespace Magenesis.Core
{
    public enum RunScreen
    {
        Title = 0,
        OriginSelect = 1,
        Map = 2,
        Combat = 3,
        Reward = 4,
        Forge = 5,
        Event = 6,
        Merchant = 7,
        Victory = 8,
        Defeat = 9
    }

    public class ExpeditionSession
    {
        public readonly int RunSeed;
        public readonly WizardOriginId Origin;
        public readonly ExpeditionMap Map;

        public RunScreen Screen { get; set; }
        public Combatant Player { get; private set; }
        public int Gold { get; private set; }
        public readonly List<RelicId> Relics = new List<RelicId>();

        public readonly List<WordCard> MasterWordDeck = new List<WordCard>();
        public readonly List<GemDie> MasterGemPouch = new List<GemDie>();

        public MapNode ActiveNode { get; private set; }
        public CombatEngine CurrentCombat { get; private set; }
        public List<RewardBundle> CurrentRewards { get; private set; } = new List<RewardBundle>();
        public RelicId? PendingBonusRelic { get; private set; }
        public SpellcraftEventData ActiveEvent { get; private set; }
        public string LastEventOutcome { get; private set; }
        public List<ShopOffer> CurrentShop { get; private set; } = new List<ShopOffer>();

        private readonly Random _rng;
        private int _nextId = 200;

        public ExpeditionSession(int seed, WizardOriginId origin)
        {
            RunSeed = seed;
            Origin = origin;
            _rng = new Random(seed);
            Map = ExpeditionMap.Generate(seed);
            Gold = 60;
            Screen = RunScreen.Map;

            Player = new Combatant("player", ExpeditionCatalog.OriginName(origin), "wizard", 70, isPlayer: true);

            // Crisp 8-Card Base Grimoire (zero dead lane verbs!)
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Strike));
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Strike, RuneId.Focus));
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Ward));
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Ward));
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Cleave));
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Hex));
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Amplify));
            MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Nova));

            // Base 5-Element Gemstone Pouch
            MasterGemPouch.Add(new GemDie(NextId("g"), "Cinder Ruby", Element.Fire, 6, DieEnchant.None));
            MasterGemPouch.Add(new GemDie(NextId("g"), "Rime Sapphire", Element.Frost, 6, DieEnchant.None));
            MasterGemPouch.Add(new GemDie(NextId("g"), "Moss Peridot", Element.Verdure, 6, DieEnchant.None));
            MasterGemPouch.Add(new GemDie(NextId("g"), "Shade Onyx", Element.Void, 6, DieEnchant.None));
            MasterGemPouch.Add(new GemDie(NextId("g"), "Dawn Topaz", Element.Radiance, 6, DieEnchant.Loaded));

            switch (origin)
            {
                case WizardOriginId.PyreWeaver:
                    MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Strike, RuneId.Surge));
                    MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Transmute));
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Blazing Garnet", Element.Fire, 8, DieEnchant.Volatile));
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Twin Spinel", Element.Fire, 6, DieEnchant.Twin));
                    AddRelic(RelicId.PyromancersFlint);
                    break;
                case WizardOriginId.FrostGlasswright:
                    MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Mirror));
                    MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Ward, RuneId.Focus));
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Glass Sapphire", Element.Frost, 8, DieEnchant.Glass));
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Mirror Beryl", Element.Radiance, 6, DieEnchant.Twin));
                    AddRelic(RelicId.CryoPrism);
                    break;
                case WizardOriginId.BlightBotanist:
                    MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Catalyze, RuneId.Empower));
                    MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Siphon, RuneId.Focus));
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Growing Emerald", Element.Verdure, 8, DieEnchant.Growing));
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Abyssal Obsidian", Element.Void, 8, DieEnchant.Loaded));
                    AddRelic(RelicId.MycelialIdol);
                    break;
            }
        }

        public void AddRelic(RelicId r)
        {
            if (!Relics.Contains(r)) Relics.Add(r);
        }

        public bool EnterNode(string nodeId)
        {
            var node = Map.GetNode(nodeId);
            if (node == null || !node.Available) return false;

            ActiveNode = node;
            Map.MarkVisitedAndAdvance(nodeId);

            switch (node.Type)
            {
                case MapNodeType.Skirmish:
                case MapNodeType.RivalWizard:
                case MapNodeType.Boss:
                    StartCombatForNode(node);
                    Screen = RunScreen.Combat;
                    break;
                case MapNodeType.Forge:
                    Screen = RunScreen.Forge;
                    break;
                case MapNodeType.Event:
                    ActiveEvent = ExpeditionCatalog.BuildEvent(RunSeed + node.Row * 31 + node.Col * 7);
                    LastEventOutcome = null;
                    Screen = RunScreen.Event;
                    break;
                case MapNodeType.Merchant:
                    BuildMerchantOffers();
                    Screen = RunScreen.Merchant;
                    break;
            }
            return true;
        }

        private void StartCombatForNode(MapNode node)
        {
            Player.Ward = 0;
            Player.Burn = 0;
            Player.Chill = 0;
            Player.Rot = 0;
            Player.ReflectPercent = 0;

            var enemies = BuildEnemiesForNode(node);
            CurrentCombat = new CombatEngine(
                RunSeed + node.Row * 997 + node.Col * 131,
                Player,
                enemies,
                MasterWordDeck,
                MasterGemPouch,
                Relics);
        }

        public void CompleteActiveCombat()
        {
            if (CurrentCombat.State == Outcome.Defeat)
            {
                Screen = RunScreen.Defeat;
                return;
            }
            if (ActiveNode != null && ActiveNode.Type == MapNodeType.Boss)
            {
                Screen = RunScreen.Victory;
                return;
            }

            bool elite = ActiveNode != null && ActiveNode.Type == MapNodeType.RivalWizard;
            Gold += elite ? 52 : 28;
            PendingBonusRelic = elite ? PickUnownedRelic() : null;
            if (PendingBonusRelic.HasValue) AddRelic(PendingBonusRelic.Value);

            BuildRewardBundles(elite);
            Screen = RunScreen.Reward;
        }

        public void PickRewardAndReturnToMap(int index)
        {
            if (index >= 0 && index < CurrentRewards.Count)
            {
                var r = CurrentRewards[index];
                if (r.Word != null) MasterWordDeck.Add(r.Word);
                if (r.Gem != null) MasterGemPouch.Add(r.Gem);
            }
            CurrentRewards.Clear();
            PendingBonusRelic = null;
            Screen = RunScreen.Map;
        }

        // === Arcane Forge Crafts ===
        public string ForgeRest()
        {
            int heal = Math.Min(Player.MaxHp - Player.Hp, 26);
            Player.Hp += heal;
            Screen = RunScreen.Map;
            return $"Rested at the Forge (+{heal} HP).";
        }

        public string ForgePolishGem(GemDie gem)
        {
            if (gem == null) return "Select a Die.";
            gem.Sides = StepUpDie(gem.Sides);
            Screen = RunScreen.Map;
            return $"Polished {gem.SpecimenName} to d{gem.Sides}!";
        }

        public string ForgeEnchantGem(GemDie gem, DieEnchant enchant)
        {
            if (gem == null) return "Select a Die.";
            gem.Enchant = enchant;
            Screen = RunScreen.Map;
            return $"Enchanted {gem.SpecimenName} with {enchant.ToString().ToUpper()}!";
        }

        public string ForgeInscribeRune(WordCard word, RuneId rune)
        {
            if (word == null) return "Select a Word.";
            word.Rune = rune;
            Screen = RunScreen.Map;
            return $"Inscribed {rune} onto {word.Word}!";
        }

        public static int StepUpDie(int sides)
        {
            if (sides < 6) return 6;
            if (sides < 8) return 8;
            if (sides < 10) return 10;
            if (sides < 12) return 12;
            return 20;
        }

        // === Alchemy Event Resolution ===
        public string ResolveEventChoice(int idx)
        {
            if (ActiveEvent == null || idx < 0 || idx >= ActiveEvent.Choices.Count) return string.Empty;
            string res;

            if (ActiveEvent.Id == "glass_crucible")
            {
                if (idx == 0)
                {
                    var top = MasterGemPouch.OrderByDescending(g => g.Sides).First();
                    top.Enchant = DieEnchant.Glass;
                    res = $"{top.SpecimenName} (d{top.Sides}) transmuted into GLASS (x2 Power)!";
                }
                else if (idx == 1)
                {
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Crucible Garnet", Element.Fire, 10, DieEnchant.Volatile));
                    res = "Claimed Crucible Garnet (Fire d10 · VOLATILE)!";
                }
                else
                {
                    Player.Hp = Math.Min(Player.MaxHp, Player.Hp + 18);
                    Gold += 25;
                    res = "Restored +18 HP and gained +25 Gold.";
                }
            }
            else if (ActiveEvent.Id == "astral_lapidary")
            {
                if (idx == 0)
                {
                    Player.Hp = Math.Max(1, Player.Hp - 10);
                    MasterGemPouch.Add(new GemDie(NextId("g"), "Starlight Opal", Element.Radiance, 20, DieEnchant.Growing));
                    res = "Paid 10 HP to forge a legendary Starlight Opal (Radiance d20 · GROWING)!";
                }
                else if (idx == 1)
                {
                    var g = MasterGemPouch.FirstOrDefault(x => x.Enchant == DieEnchant.None) ?? MasterGemPouch[0];
                    g.Enchant = DieEnchant.Twin;
                    res = $"Enchanted {g.SpecimenName} into a TWIN Die!";
                }
                else
                {
                    Gold += 55;
                    res = "Pocketed +55 Gold in silver dust.";
                }
            }
            else
            {
                if (idx == 0)
                {
                    var rel = PickUnownedRelic();
                    if (rel.HasValue) AddRelic(rel.Value);
                    Player.Hp = Math.Min(Player.MaxHp, Player.Hp + 10);
                    res = rel.HasValue ? $"Claimed {ExpeditionCatalog.RelicName(rel.Value)} + 10 HP!" : "Restored +10 HP!";
                }
                else if (idx == 1)
                {
                    MasterWordDeck.Add(new WordCard(NextId("w"), WordId.Nova, RuneId.Empower));
                    res = "Added Empower NOVA (3-socket double-reaction finisher) to your Grimoire!";
                }
                else
                {
                    var weak = MasterGemPouch.OrderBy(g => g.Sides).First();
                    weak.Sides = StepUpDie(StepUpDie(weak.Sides));
                    res = $"Polished {weak.SpecimenName} up two tiers to d{weak.Sides}!";
                }
            }

            LastEventOutcome = res;
            return res;
        }

        // === Merchant ===
        private void BuildMerchantOffers()
        {
            CurrentShop.Clear();
            var rel = PickUnownedRelic();
            if (rel.HasValue)
            {
                CurrentShop.Add(new ShopOffer
                {
                    Id = "shop_relic",
                    Title = ExpeditionCatalog.RelicName(rel.Value),
                    Subtitle = ExpeditionCatalog.RelicDesc(rel.Value),
                    Price = 60,
                    Relic = rel.Value
                });
            }

            CurrentShop.Add(new ShopOffer
            {
                Id = "shop_gem1",
                Title = "Solar Opal (Radiance d10 · Twin)",
                Subtitle = "Echoes back into your tray when cast!",
                Price = 45,
                Gem = new GemDie(NextId("g"), "Solar Opal", Element.Radiance, 10, DieEnchant.Twin)
            });

            CurrentShop.Add(new ShopOffer
            {
                Id = "shop_gem2",
                Title = "Abyssal Diamond (Void d12 · Glass)",
                Subtitle = "GLASS x2 POWER! Massive 24+ burst potential.",
                Price = 55,
                Gem = new GemDie(NextId("g"), "Abyssal Diamond", Element.Void, 12, DieEnchant.Glass)
            });

            CurrentShop.Add(new ShopOffer
            {
                Id = "shop_word",
                Title = "Echo Amplify",
                Subtitle = "Boosts ALL Tray Dice by +2 now AND again next turn!",
                Price = 40,
                Word = new WordCard(NextId("w"), WordId.Amplify, RuneId.Echo)
            });
        }

        public bool BuyShopOffer(string id, out string msg)
        {
            var offer = CurrentShop.FirstOrDefault(o => o.Id == id);
            if (offer == null || offer.Purchased) { msg = "Already sold."; return false; }
            if (Gold < offer.Price) { msg = $"Need {offer.Price}g."; return false; }
            Gold -= offer.Price;
            offer.Purchased = true;
            if (offer.Relic.HasValue) AddRelic(offer.Relic.Value);
            if (offer.Gem != null) MasterGemPouch.Add(offer.Gem);
            if (offer.Word != null) MasterWordDeck.Add(offer.Word);
            msg = $"Bought {offer.Title}!";
            return true;
        }

        private void BuildRewardBundles(bool elite)
        {
            int dieSize = elite ? 10 : 8;
            CurrentRewards = new List<RewardBundle>
            {
                new RewardBundle
                {
                    Title = elite ? "Arch-Pyre Pack" : "Wildfire Pack",
                    Subtitle = $"Surge Strike + Volatile Garnet (Fire d{dieSize})",
                    Word = new WordCard(NextId("w"), WordId.Strike, RuneId.Surge),
                    Gem = new GemDie(NextId("g"), "Volatile Garnet", Element.Fire, dieSize, DieEnchant.Volatile)
                },
                new RewardBundle
                {
                    Title = elite ? "Prism Engine Pack" : "Dice Engine Pack",
                    Subtitle = $"Echo Amplify + Twin Sapphire (Frost d{dieSize})",
                    Word = new WordCard(NextId("w"), WordId.Amplify, RuneId.Echo),
                    Gem = new GemDie(NextId("g"), "Twin Sapphire", Element.Frost, dieSize, DieEnchant.Twin)
                },
                new RewardBundle
                {
                    Title = elite ? "Eclipse Finisher Pack" : "Alchemist Pack",
                    Subtitle = $"Empower Nova + Growing Onyx (Void d{dieSize})",
                    Word = new WordCard(NextId("w"), WordId.Nova, RuneId.Empower),
                    Gem = new GemDie(NextId("g"), "Growing Onyx", Element.Void, dieSize, DieEnchant.Growing)
                }
            };
        }

        private List<Combatant> BuildEnemiesForNode(MapNode node)
        {
            if (node.Type == MapNodeType.Boss)
            {
                return new List<Combatant>
                {
                    new Combatant("glass-regent", "Archmage Glass Regent", "boss-glass-regent", 118, false, true)
                };
            }
            if (node.Type == MapNodeType.RivalWizard)
            {
                if (node.Row <= 2)
                {
                    return new List<Combatant>
                    {
                        new Combatant("rival-ash", "Rival Ashbound Magus", "boss-ashbound-magus", 64, false, true),
                        new Combatant("ember-fam", "Ember Familiar", "ember", 24)
                    };
                }
                return new List<Combatant>
                {
                    new Combatant("rival-briar", "Rival Briarheart Warlock", "boss-briarheart", 76, false, true),
                    new Combatant("rime-fam", "Rime Familiar", "rime", 28)
                };
            }

            int scale = node.Row * 5;
            int pick = (node.Row + node.Col) % 3;
            if (pick == 0)
                return new List<Combatant> { new Combatant("rime-wisp", "Rime Wisp", "rime-wisp", 28 + scale), new Combatant("cinder-hound", "Cinder Hound", "cinder-hound", 26 + scale) };
            if (pick == 1)
                return new List<Combatant> { new Combatant("thorn-beast", "Thorn Beast", "thorn-beast", 36 + scale), new Combatant("wandering-spirit", "Wandering Spirit", "wandering-spirit", 28 + scale) };
            return new List<Combatant> { new Combatant("ash-adept", "Initiate Pyromancer", "magus", 34 + scale), new Combatant("grave-husk", "Grave Husk", "zombie", 30 + scale) };
        }

        private RelicId? PickUnownedRelic()
        {
            var pool = new List<RelicId>();
            foreach (RelicId r in Enum.GetValues(typeof(RelicId)))
                if (!Relics.Contains(r)) pool.Add(r);
            return pool.Count == 0 ? (RelicId?)null : pool[_rng.Next(pool.Count)];
        }

        private string NextId(string prefix) => $"{prefix}_{++_nextId}";
    }
}
