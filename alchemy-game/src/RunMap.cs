using System;
using System.Collections.Generic;

namespace Magenesis.Core
{
    public enum WizardOriginId
    {
        PyreWeaver = 0,
        FrostGlasswright = 1,
        BlightBotanist = 2
    }

    public enum RelicId
    {
        PyromancersFlint = 0, // First Fire cast each combat applies +4 Burn to ALL enemies
        CryoPrism = 1,        // Whenever you apply Chill, gain +4 Ward
        MycelialIdol = 2,     // Every Pair Reaction restores +3 HP & +2 power
        LoadedBrass = 3,      // Any die rolling 1 or 2 flips to 4!
        SurgeResonator = 4,   // Every SURGE draws +1 Word & grants +1 Free Reroll!
        AlchemistsMortar = 5, // Pair Reactions deal +50% bonus damage/healing!
        SiphonChalice = 6,    // Defeating an enemy heals +5 HP & draws +1 Fresh Die!
        AetherAnvil = 7,      // Start every battle with +8 Ward & +1 extra Reroll!
        GlassCrown = 8,       // Every SURGE cast gains +4 flat power!
        TwinHourglass = 9     // Any LOCKED die carried to next turn gains +2 power!
    }

    public enum MapNodeType
    {
        Skirmish = 0,
        RivalWizard = 1, // Elite Rival Wizard Duel!
        Forge = 2,       // Rest / Polish Die (d6->d20) / Enchant Die (Glass/Twin/Growing/Loaded/Volatile) / Inscribe Rune
        Event = 3,       // Alchemy Event
        Merchant = 4,    // Relic, Enchanted Die & Rune Merchant
        Boss = 5         // Archmage Boss Duel
    }

    [Serializable]
    public class MapNode
    {
        public string Id;
        public int Row;
        public int Col;
        public float XNorm;
        public MapNodeType Type;
        public string Label;
        public string BiomeKey;
        public List<string> NextNodeIds = new List<string>();
        public bool Visited;
        public bool Available;
    }

    [Serializable]
    public class ExpeditionMap
    {
        public int Rows = 7;
        public List<MapNode> Nodes = new List<MapNode>();
        public string CurrentNodeId;

        public MapNode GetNode(string id)
        {
            for (int i = 0; i < Nodes.Count; i++)
                if (Nodes[i].Id == id) return Nodes[i];
            return null;
        }

        public static ExpeditionMap Generate(int seed)
        {
            var rng = new Random(seed ^ 0x5A17);
            var map = new ExpeditionMap();
            string[] biomes = { "kiln", "cavern", "ruins", "crypt", "observatory" };

            var rowLists = new List<List<MapNode>>();
            int[] counts = { 3, 3, 4, 3, 4, 3, 1 };

            for (int r = 0; r < counts.Length; r++)
            {
                var list = new List<MapNode>();
                int cCount = counts[r];
                for (int c = 0; c < cCount; c++)
                {
                    float baseX = cCount == 1 ? 0.5f : (0.16f + (0.68f * c / (cCount - 1)));
                    float jitter = cCount == 1 ? 0f : ((float)(rng.NextDouble() * 0.06 - 0.03));
                    MapNodeType type = ChooseNodeType(r, c, rng);
                    string biome = r == 6 ? "observatory" : biomes[(r + c + seed) % 4];
                    var node = new MapNode
                    {
                        Id = $"r{r}_c{c}",
                        Row = r,
                        Col = c,
                        XNorm = Math.Max(0.10f, Math.Min(0.90f, baseX + jitter)),
                        Type = type,
                        Label = NodeLabel(type),
                        BiomeKey = biome,
                        Available = (r == 0)
                    };
                    list.Add(node);
                    map.Nodes.Add(node);
                }
                rowLists.Add(list);
            }

            for (int r = 0; r < rowLists.Count - 1; r++)
            {
                var cur = rowLists[r];
                var nxt = rowLists[r + 1];
                var incoming = new HashSet<string>();

                for (int i = 0; i < cur.Count; i++)
                {
                    int mapped = nxt.Count == 1 ? 0 : (int)Math.Round(i * (nxt.Count - 1.0) / Math.Max(1, cur.Count - 1));
                    cur[i].NextNodeIds.Add(nxt[mapped].Id);
                    incoming.Add(nxt[mapped].Id);

                    int alt = mapped + (rng.Next(2) == 0 ? 1 : -1);
                    if (alt >= 0 && alt < nxt.Count && alt != mapped && rng.NextDouble() < 0.72)
                    {
                        if (!cur[i].NextNodeIds.Contains(nxt[alt].Id))
                        {
                            cur[i].NextNodeIds.Add(nxt[alt].Id);
                            incoming.Add(nxt[alt].Id);
                        }
                    }
                }

                for (int j = 0; j < nxt.Count; j++)
                {
                    if (!incoming.Contains(nxt[j].Id))
                    {
                        int src = (int)Math.Round(j * (cur.Count - 1.0) / Math.Max(1, nxt.Count - 1));
                        if (!cur[src].NextNodeIds.Contains(nxt[j].Id))
                            cur[src].NextNodeIds.Add(nxt[j].Id);
                    }
                }
            }
            return map;
        }

        public void MarkVisitedAndAdvance(string nodeId)
        {
            var node = GetNode(nodeId);
            if (node == null) return;
            node.Visited = true;
            CurrentNodeId = nodeId;
            for (int i = 0; i < Nodes.Count; i++)
                Nodes[i].Available = node.NextNodeIds.Contains(Nodes[i].Id);
        }

        private static MapNodeType ChooseNodeType(int row, int col, Random rng)
        {
            if (row == 0) return MapNodeType.Skirmish;
            if (row == 6) return MapNodeType.Boss;
            if (row == 5) return col == 0 ? MapNodeType.Merchant : MapNodeType.Forge;
            if (row == 2) return col % 2 == 0 ? MapNodeType.Event : MapNodeType.RivalWizard;
            if (row == 4) return col % 2 == 0 ? MapNodeType.RivalWizard : MapNodeType.Forge;

            int roll = rng.Next(100);
            if (roll < 40) return MapNodeType.Skirmish;
            if (roll < 64) return MapNodeType.Event;
            if (roll < 82) return MapNodeType.Merchant;
            return MapNodeType.RivalWizard;
        }

        public static string NodeLabel(MapNodeType t)
        {
            switch (t)
            {
                case MapNodeType.Skirmish: return "Skirmish";
                case MapNodeType.RivalWizard: return "Rival Wizard";
                case MapNodeType.Forge: return "Arcane Forge";
                case MapNodeType.Event: return "Alchemy Event";
                case MapNodeType.Merchant: return "Gem Merchant";
                case MapNodeType.Boss: return "Archmage Boss";
                default: return t.ToString();
            }
        }
    }

    public class SpellcraftEventChoice
    {
        public string Label;
        public string Description;
        public Element? AccentElement;
    }

    public class SpellcraftEventData
    {
        public string Id;
        public string Title;
        public string ArtKey;
        public string Prompt;
        public List<SpellcraftEventChoice> Choices = new List<SpellcraftEventChoice>();
    }

    public class ShopOffer
    {
        public string Id;
        public string Title;
        public string Subtitle;
        public int Price;
        public bool Purchased;
        public GemDie Gem;
        public WordCard Word;
        public RelicId? Relic;
    }

    public static class ExpeditionCatalog
    {
        public static string OriginName(WizardOriginId o)
        {
            switch (o)
            {
                case WizardOriginId.PyreWeaver: return "Pyre Weaver";
                case WizardOriginId.FrostGlasswright: return "Frost Glasswright";
                case WizardOriginId.BlightBotanist: return "Blight Botanist";
                default: return o.ToString();
            }
        }

        public static string OriginTagline(WizardOriginId o)
        {
            switch (o)
            {
                case WizardOriginId.PyreWeaver: return "Volatile SURGE & Wildfire burst.\nStarts with Volatile Garnet d8 + Surge Strike + Pyromancer's Flint.";
                case WizardOriginId.FrostGlasswright: return "Shatter x1.5 & Glass-die precision.\nStarts with Glass Sapphire d8 + Mirror + Cryo Prism.";
                case WizardOriginId.BlightBotanist: return "Pair Reaction & Rot engine.\nStarts with Growing Emerald d8 + Catalyze + Mycelial Idol.";
                default: return string.Empty;
            }
        }

        public static Element OriginElement(WizardOriginId o)
        {
            switch (o)
            {
                case WizardOriginId.PyreWeaver: return Element.Fire;
                case WizardOriginId.FrostGlasswright: return Element.Frost;
                case WizardOriginId.BlightBotanist: return Element.Verdure;
                default: return Element.Fire;
            }
        }

        public static string RelicName(RelicId r)
        {
            switch (r)
            {
                case RelicId.PyromancersFlint: return "Pyromancer's Flint";
                case RelicId.CryoPrism: return "Cryo Prism";
                case RelicId.MycelialIdol: return "Mycelial Idol";
                case RelicId.LoadedBrass: return "Loaded Brass";
                case RelicId.SurgeResonator: return "Surge Resonator";
                case RelicId.AlchemistsMortar: return "Alchemist's Mortar";
                case RelicId.SiphonChalice: return "Siphon Chalice";
                case RelicId.AetherAnvil: return "Aether Anvil";
                case RelicId.GlassCrown: return "Glass Crown";
                case RelicId.TwinHourglass: return "Twin Hourglass";
                default: return r.ToString();
            }
        }

        public static string RelicDesc(RelicId r)
        {
            switch (r)
            {
                case RelicId.PyromancersFlint: return "First Fire cast each fight applies +4 Burn to ALL enemies.";
                case RelicId.CryoPrism: return "Whenever you apply Chill, gain +4 Ward.";
                case RelicId.MycelialIdol: return "Every Pair Reaction restores +3 HP & adds +2 power.";
                case RelicId.LoadedBrass: return "Any die rolling 1 or 2 automatically flips to 4!";
                case RelicId.SurgeResonator: return "Every SURGE draws +1 Word & grants +1 Free Reroll!";
                case RelicId.AlchemistsMortar: return "All Pair Reactions deal +50% bonus damage & healing!";
                case RelicId.SiphonChalice: return "Defeating an enemy restores +5 HP & draws +1 Fresh Die!";
                case RelicId.AetherAnvil: return "Begin every battle with +8 Ward & +1 extra Reroll.";
                case RelicId.GlassCrown: return "Every SURGE cast gains +4 flat power!";
                case RelicId.TwinHourglass: return "LOCKED dice carried to next turn gain +2 power!";
                default: return string.Empty;
            }
        }

        public static SpellcraftEventData BuildEvent(int seed)
        {
            int idx = Math.Abs(seed) % 3;
            if (idx == 0)
            {
                return new SpellcraftEventData
                {
                    Id = "glass_crucible",
                    Title = "The Glass Alchemist's Crucible",
                    ArtKey = "cavern",
                    Prompt = "A furnace of clear crystal hums with liquid starlight. Drop a gemstone inside to transmute it into volatile Glass.",
                    Choices = new List<SpellcraftEventChoice>
                    {
                        new SpellcraftEventChoice { Label = "Enchant your strongest Die into GLASS (x2 Power!)", Description = "Double its power forever! (Cracks down a tier if cast on a 1.)", AccentElement = Element.Frost },
                        new SpellcraftEventChoice { Label = "Forge a new d10 Volatile Garnet", Description = "Add a Fire d10 (Volatile: SURGEs on 9 or 10!) to your pouch.", AccentElement = Element.Fire },
                        new SpellcraftEventChoice { Label = "Drink from the cooling spring", Description = "Restore +18 HP & gain +25 Gold." }
                    }
                };
            }
            if (idx == 1)
            {
                return new SpellcraftEventData
                {
                    Id = "astral_lapidary",
                    Title = "The Astral Lapidary",
                    ArtKey = "observatory",
                    Prompt = "An abandoned gem-cutter's wheel still spins by itself. Silver dust coats a tray of uncut twenty-sided crystals.",
                    Choices = new List<SpellcraftEventChoice>
                    {
                        new SpellcraftEventChoice { Label = "Cut a legendary d20 Starlight Opal (-10 HP)", Description = "Pay 10 HP in blood-focus to claim a Radiance d20 (Growing)!", AccentElement = Element.Radiance },
                        new SpellcraftEventChoice { Label = "Enchant a Die into TWIN (Echoes back when cast!)", Description = "Turn one of your dice into a Twin combo-engine die.", AccentElement = Element.Void },
                        new SpellcraftEventChoice { Label = "Pocket the silver dust", Description = "Gain +55 Gold." }
                    }
                };
            }
            return new SpellcraftEventData
            {
                Id = "briar_alembic",
                Title = "The Overgrown Alembic",
                ArtKey = "ruins",
                Prompt = "Bioluminescent vines coil around a cracked brass still dripping emerald ichor and forgotten Relics.",
                Choices = new List<SpellcraftEventChoice>
                {
                    new SpellcraftEventChoice { Label = "Claim the Relic inside the briars", Description = "Gain a random build-defining Relic & +10 HP!", AccentElement = Element.Verdure },
                    new SpellcraftEventChoice { Label = "Draft an Empowered NOVA Finisher", Description = "Add Empower NOVA (3-socket double-reaction nuke!) to your Grimoire.", AccentElement = Element.Fire },
                    new SpellcraftEventChoice { Label = "Polish your weakest Die up 2 tiers", Description = "Jump your smallest die straight up (d6 -> d10, d8 -> d12)!" }
                }
            };
        }
    }
}
