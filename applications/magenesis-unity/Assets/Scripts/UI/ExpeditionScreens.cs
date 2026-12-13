using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Magenesis.Core;

namespace Magenesis.UI
{
    /// <summary>
    /// Renders the non-combat adventure screens: Title / Play Menu, Wizard Origin Select,
    /// Slay-the-Spire Branching Expedition Map, Arcane Forge, Open-Grimoire Events, Relic Merchant, and Codex.
    /// </summary>
    public static class ExpeditionScreens
    {
        public static void RenderTitle(
            Transform root,
            bool hasActiveRun,
            Action onNewExpedition,
            Action onContinue,
            Action onCodex,
            Action onQuit)
        {
            UiFactory.ClearChildren(root);

            // Rotating giant golden Arcane Astrolabe behind title!
            var sigilOuter = new GameObject("TitleSigilOuter", typeof(RectTransform), typeof(Image));
            sigilOuter.transform.SetParent(root, false);
            var soRt = sigilOuter.GetComponent<RectTransform>();
            soRt.anchorMin = new Vector2(0.5f, 0.54f);
            soRt.anchorMax = new Vector2(0.5f, 0.54f);
            soRt.sizeDelta = new Vector2(680f, 680f);
            var soImg = sigilOuter.GetComponent<Image>();
            soImg.sprite = ProceduralArt.ArcaneSigilSprite(256);
            soImg.color = new Color(0.95f, 0.78f, 0.34f, 0.28f);
            soImg.raycastTarget = false;
            sigilOuter.AddComponent<RotateSigil>().DegreesPerSecond = 8f;

            var sigilInner = new GameObject("TitleSigilInner", typeof(RectTransform), typeof(Image));
            sigilInner.transform.SetParent(root, false);
            var siRt = sigilInner.GetComponent<RectTransform>();
            siRt.anchorMin = new Vector2(0.5f, 0.54f);
            siRt.anchorMax = new Vector2(0.5f, 0.54f);
            siRt.sizeDelta = new Vector2(450f, 450f);
            var siImg = sigilInner.GetComponent<Image>();
            siImg.sprite = ProceduralArt.ArcaneSigilSprite(256);
            siImg.color = new Color(0.58f, 0.42f, 0.96f, 0.26f);
            siImg.raycastTarget = false;
            sigilInner.AddComponent<RotateSigil>().DegreesPerSecond = -13f;

            // Hero Wizard & Archmage silhouettes flanking the title (inside anchored holders so AspectRatioFitter stays framed!)
            var leftHolder = new GameObject("LeftWizHolder", typeof(RectTransform));
            leftHolder.transform.SetParent(root, false);
            var lhRt = leftHolder.GetComponent<RectTransform>();
            lhRt.anchorMin = new Vector2(0.03f, 0.06f);
            lhRt.anchorMax = new Vector2(0.28f, 0.80f);
            lhRt.offsetMin = Vector2.zero; lhRt.offsetMax = Vector2.zero;
            var leftWiz = UiFactory.ArtImage(leftHolder.transform, "LeftWiz", "Art/Figures/wizard");
            leftWiz.raycastTarget = false;
            leftHolder.AddComponent<FigureRig>().BobAmplitude = 6f;

            var rightHolder = new GameObject("RightBossHolder", typeof(RectTransform));
            rightHolder.transform.SetParent(root, false);
            var rhRt = rightHolder.GetComponent<RectTransform>();
            rhRt.anchorMin = new Vector2(0.72f, 0.06f);
            rhRt.anchorMax = new Vector2(0.97f, 0.82f);
            rhRt.offsetMin = Vector2.zero; rhRt.offsetMax = Vector2.zero;
            var rightBoss = UiFactory.ArtImage(rightHolder.transform, "RightBoss", "Art/Figures/boss-glass-regent");
            rightBoss.raycastTarget = false;
            var rbRig = rightHolder.AddComponent<FigureRig>();
            rbRig.BobAmplitude = 6f;
            rbRig.PhaseOffset = 1.6f;

            // Main Title Crest
            var title = UiFactory.Label(root, "MainTitle", "MAGENESIS", 86, new Color(1f, 0.91f, 0.62f, 1f), TextAnchor.MiddleCenter, true);
            title.rectTransform.anchorMin = new Vector2(0.20f, 0.64f);
            title.rectTransform.anchorMax = new Vector2(0.80f, 0.84f);
            title.rectTransform.offsetMin = Vector2.zero;
            title.rectTransform.offsetMax = Vector2.zero;
            var ol = title.gameObject.AddComponent<Outline>();
            ol.effectColor = new Color(0.08f, 0.04f, 0.14f, 0.98f);
            ol.effectDistance = new Vector2(4f, -4f);

            var sub = UiFactory.Label(root, "SubTitle", "FORGE SPELLS  ·  ENCHANT GEMSTONE DICE  ·  UNLEASH ALCHEMY", 21,
                new Color(0.86f, 0.88f, 0.96f, 0.95f), TextAnchor.MiddleCenter, true);
            sub.rectTransform.anchorMin = new Vector2(0.20f, 0.56f);
            sub.rectTransform.anchorMax = new Vector2(0.80f, 0.64f);
            sub.rectTransform.offsetMin = Vector2.zero;
            sub.rectTransform.offsetMax = Vector2.zero;

            // Center Play Menu Buttons
            var col = new GameObject("MenuBtns", typeof(RectTransform), typeof(VerticalLayoutGroup));
            col.transform.SetParent(root, false);
            var cRt = col.GetComponent<RectTransform>();
            cRt.anchorMin = new Vector2(0.36f, 0.14f);
            cRt.anchorMax = new Vector2(0.64f, 0.51f);
            cRt.offsetMin = Vector2.zero;
            cRt.offsetMax = Vector2.zero;
            var v = col.GetComponent<VerticalLayoutGroup>();
            v.spacing = 16f;
            v.childControlWidth = true;
            v.childControlHeight = true;
            v.childForceExpandWidth = true;
            v.childForceExpandHeight = true;

            if (hasActiveRun)
            {
                UiFactory.ActionButton(col.transform, "ContinueBtn", "CONTINUE EXPEDITION",
                    new Color(0.20f, 0.42f, 0.26f, 0.98f), new Color(0.65f, 0.98f, 0.72f, 1f), 24, onContinue);
            }

            UiFactory.ActionButton(col.transform, "NewBtn", "NEW EXPEDITION",
                new Color(0.64f, 0.26f, 0.14f, 0.98f), new Color(1f, 0.84f, 0.36f, 1f), 25, onNewExpedition);

            UiFactory.ActionButton(col.transform, "CodexBtn", "ALCHEMY CODEX  (Reactions & Enchants)",
                new Color(0.18f, 0.14f, 0.30f, 0.96f), new Color(0.70f, 0.58f, 0.95f, 1f), 20, onCodex);

            UiFactory.ActionButton(col.transform, "QuitBtn", "QUIT TO DESKTOP",
                new Color(0.16f, 0.14f, 0.18f, 0.92f), new Color(0.50f, 0.48f, 0.56f, 0.9f), 19, onQuit);
        }

        public static void RenderOriginSelect(Transform root, Action<WizardOriginId> onPickOrigin, Action onBack)
        {
            UiFactory.ClearChildren(root);

            var hdr = UiFactory.Label(root, "Hdr", "<b>CHOOSE YOUR WIZARD ORIGIN</b>\n<size=19><color=#d4d0e6>Each origin begins with a signature Gemstone Die, an inscribed Word, and a build-defining Relic.</color></size>",
                34, new Color(1f, 0.90f, 0.60f, 1f), TextAnchor.MiddleCenter, true);
            hdr.rectTransform.anchorMin = new Vector2(0.10f, 0.82f);
            hdr.rectTransform.anchorMax = new Vector2(0.90f, 0.96f);
            hdr.rectTransform.offsetMin = Vector2.zero;
            hdr.rectTransform.offsetMax = Vector2.zero;

            var row = new GameObject("OriginRow", typeof(RectTransform), typeof(HorizontalLayoutGroup));
            row.transform.SetParent(root, false);
            var rRt = row.GetComponent<RectTransform>();
            rRt.anchorMin = new Vector2(0.08f, 0.18f);
            rRt.anchorMax = new Vector2(0.92f, 0.78f);
            rRt.offsetMin = Vector2.zero;
            rRt.offsetMax = Vector2.zero;
            var h = row.GetComponent<HorizontalLayoutGroup>();
            h.spacing = 28f;
            h.childControlWidth = true;
            h.childControlHeight = true;
            h.childForceExpandWidth = true;
            h.childForceExpandHeight = true;

            string[] cardArt = { "firestorm-law", "crystal-ward", "blight" };
            int[] startDie = { 8, 8, 8 };
            string[] startEnchant = { "VOLATILE", "GLASS x2", "GROWING" };

            for (int i = 0; i < 3; i++)
            {
                var origin = (WizardOriginId)i;
                var el = ExpeditionCatalog.OriginElement(origin);
                var ec = UiFactory.ElementColor(el);

                var btn = UiFactory.ActionButton(row.transform, "Origin_" + origin, "", UiFactory.ElementTintDark(el), ec, 20, () => onPickOrigin(origin));

                var art = UiFactory.ArtImage(btn.transform, "Art", "Art/Cards/" + cardArt[i], preserveAspect: false);
                art.raycastTarget = false;
                art.rectTransform.anchorMin = new Vector2(0.08f, 0.50f);
                art.rectTransform.anchorMax = new Vector2(0.92f, 0.90f);
                art.rectTransform.offsetMin = Vector2.zero;
                art.rectTransform.offsetMax = Vector2.zero;

                var die = new GameObject("DiePreview", typeof(RectTransform), typeof(RawImage));
                die.transform.SetParent(btn.transform, false);
                var dRt = die.GetComponent<RectTransform>();
                dRt.anchorMin = new Vector2(0.83f, 0.54f);
                dRt.anchorMax = new Vector2(0.83f, 0.54f);
                dRt.sizeDelta = new Vector2(88f, 88f);
                dRt.anchoredPosition = Vector2.zero;
                var dRaw = die.GetComponent<RawImage>();
                dRaw.texture = ProceduralArt.PolyhedralDieTexture(startDie[i], ec, true);
                dRaw.raycastTarget = false;
                var dNum = UiFactory.Label(die.transform, "N", $"d{startDie[i]}", 24, Color.white, TextAnchor.MiddleCenter, true);
                dNum.raycastTarget = false;
                UiFactory.Stretch(dNum.rectTransform);
                var dOl = dNum.gameObject.AddComponent<Outline>();
                dOl.effectColor = new Color(0f, 0f, 0f, 0.92f); dOl.effectDistance = new Vector2(1.8f, -1.8f);

                var ePill = UiFactory.PanelBox(btn.transform, "StartEnchantPill", new Color(0.16f, 0.11f, 0.04f, 0.96f), new Color(1f, 0.86f, 0.36f, 1f), 1.5f);
                var epRt = ePill.GetComponent<RectTransform>();
                epRt.anchorMin = new Vector2(0.56f, 0.43f);
                epRt.anchorMax = new Vector2(0.94f, 0.495f);
                epRt.offsetMin = Vector2.zero;
                epRt.offsetMax = Vector2.zero;
                ePill.GetComponent<Image>().raycastTarget = false;
                var epLbl = UiFactory.Label(ePill.transform, "EPL", $"✦ {startEnchant[i]}", 12, new Color(1f, 0.92f, 0.52f, 1f), TextAnchor.MiddleCenter, true);
                epLbl.raycastTarget = false;
                UiFactory.Stretch(epLbl.rectTransform, 4, 0);

                var lbl = UiFactory.Label(btn.transform, "Txt",
                    $"<size=28><b>{ExpeditionCatalog.OriginName(origin)}</b></size>\n<color=#ffe08a>{el} Affinity</color>\n\n<size=16>{ExpeditionCatalog.OriginTagline(origin)}</size>",
                    20, Color.white, TextAnchor.UpperCenter, false);
                lbl.raycastTarget = false;
                lbl.rectTransform.anchorMin = new Vector2(0.06f, 0.04f);
                lbl.rectTransform.anchorMax = new Vector2(0.94f, 0.415f);
                lbl.rectTransform.offsetMin = Vector2.zero;
                lbl.rectTransform.offsetMax = Vector2.zero;
            }

            var backBtn = UiFactory.ActionButton(root, "BackBtn", "← Back to Title",
                new Color(0.16f, 0.14f, 0.20f, 0.94f), new Color(0.55f, 0.55f, 0.65f, 1f), 19, onBack);
            var bRt = backBtn.GetComponent<RectTransform>();
            bRt.anchorMin = new Vector2(0.42f, 0.05f);
            bRt.anchorMax = new Vector2(0.58f, 0.13f);
            bRt.offsetMin = Vector2.zero;
            bRt.offsetMax = Vector2.zero;
        }

        /// <summary>
        /// Slay-the-Spire style 7-row branching adventure map with glowing path connectors,
        /// custom illustrated Map Node Icons, pulsing reachable nodes, and an interactive Legend.
        /// </summary>
        public static void RenderBranchingMap(Transform root, ExpeditionSession session, Action<string> onSelectNode)
        {
            UiFactory.ClearChildren(root);
            var map = session.Map;

            // Main Map Parchment/Slate Canvas (left 76%)
            var mapBoard = UiFactory.PanelBox(root, "MapBoard", new Color(0.09f, 0.07f, 0.11f, 0.86f), new Color(0.76f, 0.60f, 0.32f, 0.88f), 2.5f);
            var mbRt = mapBoard.GetComponent<RectTransform>();
            mbRt.anchorMin = new Vector2(0.03f, 0.04f);
            mbRt.anchorMax = new Vector2(0.76f, 0.91f);
            mbRt.offsetMin = Vector2.zero;
            mbRt.offsetMax = Vector2.zero;

            var mapTitle = UiFactory.Label(mapBoard.transform, "MapTitle",
                "<b>ACT I · THE SHATTERED OBSERVATORY</b>   <color=#d6c9a8>(Choose a glowing path forward toward the Archmage Boss)</color>",
                20, new Color(1f, 0.90f, 0.62f, 1f), TextAnchor.MiddleCenter, true);
            mapTitle.rectTransform.anchorMin = new Vector2(0.02f, 0.93f);
            mapTitle.rectTransform.anchorMax = new Vector2(0.98f, 0.99f);
            mapTitle.rectTransform.offsetMin = Vector2.zero;
            mapTitle.rectTransform.offsetMax = Vector2.zero;

            var graph = new GameObject("MapGraph", typeof(RectTransform));
            graph.transform.SetParent(mapBoard.transform, false);
            var gRt = graph.GetComponent<RectTransform>();
            gRt.anchorMin = new Vector2(0.04f, 0.04f);
            gRt.anchorMax = new Vector2(0.96f, 0.92f);
            gRt.offsetMin = Vector2.zero;
            gRt.offsetMax = Vector2.zero;

            // Compute normalized positions for all 21 nodes (Row 0 at bottom -> Row 6 Boss at top!)
            const float graphW = 1280f;
            const float graphH = 820f;
            var nodePositions = new Dictionary<string, Vector2>();
            foreach (var n in map.Nodes)
            {
                float x = (n.XNorm - 0.5f) * (graphW * 0.88f);
                float yNorm = n.Row / 6f;
                float y = (yNorm - 0.5f) * (graphH * 0.84f);
                nodePositions[n.Id] = new Vector2(x, y);
            }

            // 1. Draw glowing path edges FIRST (under nodes)
            foreach (var n in map.Nodes)
            {
                Vector2 pA = nodePositions[n.Id];
                foreach (var nextId in n.NextNodeIds)
                {
                    if (!nodePositions.TryGetValue(nextId, out var pB)) continue;
                    var target = map.GetNode(nextId);
                    bool isActiveEdge = (n.Id == map.CurrentNodeId && target != null && target.Available)
                        || (string.IsNullOrEmpty(map.CurrentNodeId) && n.Row == 0);
                    bool isTraveled = n.Visited && target != null && target.Visited;

                    Color edgeCol = isActiveEdge
                        ? new Color(1f, 0.86f, 0.36f, 0.92f)
                        : (isTraveled ? new Color(0.55f, 0.92f, 0.65f, 0.72f) : new Color(0.58f, 0.54f, 0.66f, 0.34f));
                    DrawDottedPath(graph.transform, pA, pB, edgeCol, isActiveEdge ? 6.5f : 4f);
                }
            }

            // 2. Draw Map Nodes with Custom Vector Icons!
            foreach (var node in map.Nodes)
            {
                var n = node;
                Vector2 pos = nodePositions[n.Id];
                bool isBoss = n.Type == MapNodeType.Boss;
                float sz = isBoss ? 104f : 72f;
                Color typeCol = MapNodeColor(n.Type);

                var nodeGo = new GameObject("Node_" + n.Id, typeof(RectTransform));
                nodeGo.transform.SetParent(graph.transform, false);
                var nRt = nodeGo.GetComponent<RectTransform>();
                nRt.anchorMin = new Vector2(0.5f, 0.5f);
                nRt.anchorMax = new Vector2(0.5f, 0.5f);
                nRt.sizeDelta = new Vector2(sz, sz);
                nRt.anchoredPosition = pos;

                // Pulsing golden halo on reachable next nodes!
                if (n.Available)
                {
                    var halo = new GameObject("Halo", typeof(RectTransform), typeof(Image));
                    halo.transform.SetParent(nodeGo.transform, false);
                    var hRt = halo.GetComponent<RectTransform>();
                    hRt.sizeDelta = new Vector2(sz * 1.45f, sz * 1.45f);
                    var hImg = halo.GetComponent<Image>();
                    hImg.sprite = ProceduralArt.RingSprite(96, 0.16f);
                    hImg.color = new Color(1f, 0.88f, 0.32f, 0.95f);
                    hImg.raycastTarget = false;
                    halo.AddComponent<PulseGlow>();
                }

                // Node Medallion Body
                Color bgCol = n.Visited
                    ? new Color(0.14f, 0.24f, 0.18f, 0.92f)
                    : (n.Available ? Color.Lerp(typeCol, Color.black, 0.52f) : new Color(0.12f, 0.11f, 0.15f, 0.88f));
                Color borderCol = n.Available
                    ? new Color(1f, 0.90f, 0.42f, 1f)
                    : (n.Visited ? new Color(0.45f, 0.92f, 0.60f, 0.9f) : Color.Lerp(typeCol, Color.gray, 0.45f));

                var med = new GameObject("Medallion", typeof(RectTransform), typeof(Image), typeof(Button));
                med.transform.SetParent(nodeGo.transform, false);
                UiFactory.Stretch(med.GetComponent<RectTransform>());
                var mImg = med.GetComponent<Image>();
                mImg.sprite = ProceduralArt.CircleSprite(64, softGlow: false);
                mImg.color = borderCol;

                var inner = new GameObject("Inner", typeof(RectTransform), typeof(Image));
                inner.transform.SetParent(med.transform, false);
                UiFactory.Stretch(inner.GetComponent<RectTransform>(), 3.5f, 3.5f);
                var iImg = inner.GetComponent<Image>();
                iImg.sprite = ProceduralArt.CircleSprite(64, softGlow: false);
                iImg.color = bgCol;
                iImg.raycastTarget = false;

                // Custom Vector Map Node Icon!
                var icon = new GameObject("Icon", typeof(RectTransform), typeof(RawImage));
                icon.transform.SetParent(med.transform, false);
                UiFactory.Stretch(icon.GetComponent<RectTransform>(), isBoss ? 14f : 11f, isBoss ? 14f : 11f);
                var icRaw = icon.GetComponent<RawImage>();
                icRaw.texture = ProceduralArt.MapNodeIconTexture(n.Type, n.Available ? Color.Lerp(typeCol, Color.white, 0.35f) : (n.Visited ? new Color(0.55f, 0.92f, 0.65f, 0.8f) : typeCol));
                icRaw.color = n.Available || n.Visited ? Color.white : new Color(0.75f, 0.75f, 0.80f, 0.72f);
                icRaw.raycastTarget = false;

                var btn = med.GetComponent<Button>();
                btn.interactable = n.Available;
                btn.onClick.AddListener(() => onSelectNode(n.Id));

                // Compact label under boss or available nodes
                if (isBoss || n.Available)
                {
                    var lbl = UiFactory.Label(nodeGo.transform, "NLbl", n.Visited ? "CLEARED" : n.Label,
                        isBoss ? 15 : 13, n.Available ? new Color(1f, 0.94f, 0.70f, 1f) : Color.white, TextAnchor.UpperCenter, true);
                    lbl.raycastTarget = false;
                    lbl.rectTransform.anchorMin = new Vector2(-0.5f, -0.36f);
                    lbl.rectTransform.anchorMax = new Vector2(1.5f, 0.02f);
                    lbl.rectTransform.offsetMin = Vector2.zero;
                    lbl.rectTransform.offsetMax = Vector2.zero;
                    var ol = lbl.gameObject.AddComponent<Outline>();
                    ol.effectColor = new Color(0f, 0f, 0f, 0.95f);
                    ol.effectDistance = new Vector2(1.5f, -1.5f);
                }
            }

            // Right Sidebar: Map Legend + Wizard Kit Summary (78%..97.5%)
            var side = UiFactory.PanelBox(root, "MapSidebar", new Color(0.08f, 0.07f, 0.12f, 0.92f), new Color(0.56f, 0.50f, 0.68f, 0.85f), 2f);
            var sRt = side.GetComponent<RectTransform>();
            sRt.anchorMin = new Vector2(0.78f, 0.04f);
            sRt.anchorMax = new Vector2(0.975f, 0.91f);
            sRt.offsetMin = Vector2.zero;
            sRt.offsetMax = Vector2.zero;

            var legHdr = UiFactory.Label(side.transform, "LegHdr", "<b>MAP LEGEND</b>", 18, new Color(1f, 0.88f, 0.56f, 1f), TextAnchor.MiddleCenter, true);
            legHdr.rectTransform.anchorMin = new Vector2(0.05f, 0.92f);
            legHdr.rectTransform.anchorMax = new Vector2(0.95f, 0.98f);
            legHdr.rectTransform.offsetMin = Vector2.zero;
            legHdr.rectTransform.offsetMax = Vector2.zero;

            var legCol = new GameObject("LegCol", typeof(RectTransform), typeof(VerticalLayoutGroup));
            legCol.transform.SetParent(side.transform, false);
            var lcRt = legCol.GetComponent<RectTransform>();
            lcRt.anchorMin = new Vector2(0.06f, 0.50f);
            lcRt.anchorMax = new Vector2(0.94f, 0.91f);
            lcRt.offsetMin = Vector2.zero;
            lcRt.offsetMax = Vector2.zero;
            var lv = legCol.GetComponent<VerticalLayoutGroup>();
            lv.spacing = 6f;
            lv.childControlWidth = true;
            lv.childControlHeight = true;
            lv.childForceExpandWidth = true;
            lv.childForceExpandHeight = true;

            foreach (MapNodeType mt in Enum.GetValues(typeof(MapNodeType)))
            {
                var rowGo = new GameObject("Leg_" + mt, typeof(RectTransform));
                rowGo.transform.SetParent(legCol.transform, false);
                var ic = new GameObject("Ic", typeof(RectTransform), typeof(RawImage));
                ic.transform.SetParent(rowGo.transform, false);
                var iRt = ic.GetComponent<RectTransform>();
                iRt.anchorMin = new Vector2(0f, 0.5f);
                iRt.anchorMax = new Vector2(0f, 0.5f);
                iRt.sizeDelta = new Vector2(36f, 36f);
                iRt.anchoredPosition = new Vector2(22f, 0f);
                ic.GetComponent<RawImage>().texture = ProceduralArt.MapNodeIconTexture(mt, MapNodeColor(mt));

                var txt = UiFactory.Label(rowGo.transform, "Txt", $"<b>{ExpeditionMap.NodeLabel(mt)}</b>", 15, Color.white, TextAnchor.MiddleLeft, true);
                txt.rectTransform.anchorMin = new Vector2(0f, 0f);
                txt.rectTransform.anchorMax = new Vector2(1f, 1f);
                txt.rectTransform.offsetMin = new Vector2(48f, 0f);
                txt.rectTransform.offsetMax = Vector2.zero;
            }

            // Current Wizard Pouch & Relics Overview (bottom half of sidebar)
            string relicList = session.Relics.Count == 0
                ? "<i>None yet</i>"
                : string.Join("\n", session.Relics.Select(r => $"<color=#ffe08a>✦ {ExpeditionCatalog.RelicName(r)}</color>\n<size=12>{ExpeditionCatalog.RelicDesc(r)}</size>"));
            string pouchList = string.Join(" · ", session.MasterGemPouch.Select(g =>
                string.IsNullOrEmpty(g.EnchantBadge) ? $"{g.Element} d{g.Sides}" : $"<color=#ffe08a>{g.Element} d{g.Sides} [{g.EnchantBadge}]</color>"));
            var kitLbl = UiFactory.Label(side.transform, "KitInfo",
                $"<b>RELICS ({session.Relics.Count})</b>\n{relicList}\n\n<b>GEM POUCH ({session.MasterGemPouch.Count})</b>\n<size=13>{pouchList}</size>",
                15, new Color(0.92f, 0.93f, 0.97f, 1f), TextAnchor.UpperLeft, false);
            kitLbl.rectTransform.anchorMin = new Vector2(0.06f, 0.04f);
            kitLbl.rectTransform.anchorMax = new Vector2(0.94f, 0.47f);
            kitLbl.rectTransform.offsetMin = Vector2.zero;
            kitLbl.rectTransform.offsetMax = Vector2.zero;
        }

        public static void RenderForge(Transform root, ExpeditionSession session, Action<string> onDone)
        {
            UiFactory.ClearChildren(root);
            var win = UiFactory.PanelBox(root, "ForgeWin", new Color(0.09f, 0.07f, 0.12f, 0.95f), new Color(1f, 0.64f, 0.24f, 1f), 3f);
            var rt = win.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0.04f, 0.07f);
            rt.anchorMax = new Vector2(0.96f, 0.89f);
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;

            var hdr = UiFactory.Label(win.transform, "Hdr",
                "<b>ARCANE FORGE & LAPIDARY</b>\n<size=17><color=#f2cfa0>Choose one craft: Rest (+26 HP), Polish a Die up to d20, bind a Balatro-grade Enchantment, or Inscribe a Rune.</color></size>",
                26, new Color(1f, 0.88f, 0.52f, 1f), TextAnchor.MiddleCenter, true);
            hdr.rectTransform.anchorMin = new Vector2(0.03f, 0.83f);
            hdr.rectTransform.anchorMax = new Vector2(0.97f, 0.97f);
            hdr.rectTransform.offsetMin = Vector2.zero;
            hdr.rectTransform.offsetMax = Vector2.zero;

            // Col 1: Rest (+26 HP) & Kit Overview
            var restBtn = UiFactory.ActionButton(win.transform, "RestBtn",
                $"<b>REST AT HEARTH</b>\n\n<color=#86efac>Restore +26 HP</color>\n\n<size=15>Current HP:\n{session.Player.Hp} / {session.Player.MaxHp}</size>",
                new Color(0.14f, 0.30f, 0.20f, 0.98f), new Color(0.55f, 0.95f, 0.66f, 1f), 19, () =>
                {
                    ProceduralSfx.Instance?.PlayLawSealed();
                    onDone(session.ForgeRest());
                });
            var rr = restBtn.GetComponent<RectTransform>();
            rr.anchorMin = new Vector2(0.025f, 0.44f);
            rr.anchorMax = new Vector2(0.215f, 0.80f);
            rr.offsetMin = Vector2.zero;
            rr.offsetMax = Vector2.zero;

            var kitBox = UiFactory.PanelBox(win.transform, "ForgeKit", new Color(0.07f, 0.07f, 0.11f, 0.94f), new Color(0.45f, 0.42f, 0.56f, 0.85f), 1.5f);
            var kr = kitBox.GetComponent<RectTransform>();
            kr.anchorMin = new Vector2(0.025f, 0.06f);
            kr.anchorMax = new Vector2(0.215f, 0.41f);
            kr.offsetMin = Vector2.zero;
            kr.offsetMax = Vector2.zero;
            var kitTxt = UiFactory.Label(kitBox.transform, "KT",
                $"<b>YOUR ALCHEMY KIT</b>\n\n<color=#ffe08a>Gem Pouch:</color> {session.MasterGemPouch.Count} Dice\n<color=#93c5fd>Grimoire:</color> {session.MasterWordDeck.Count} Words\n<color=#c4b5fd>Relics:</color> {session.Relics.Count}\n\n<size=13><color=#cbd5e1>Tip: GLASS doubles power! GROWING scales permanently on every SURGE!</color></size>",
                14, Color.white, TextAnchor.UpperLeft, false);
            UiFactory.Stretch(kitTxt.rectTransform, 12, 12);

            // Col 2: Polish Die (d6 -> d8 -> d10 -> d12 -> d20!)
            var polishBox = UiFactory.PanelBox(win.transform, "PolishBox", new Color(0.07f, 0.10f, 0.15f, 0.96f), new Color(0.45f, 0.78f, 0.98f, 0.95f), 2f);
            var pr = polishBox.GetComponent<RectTransform>();
            pr.anchorMin = new Vector2(0.232f, 0.06f);
            pr.anchorMax = new Vector2(0.478f, 0.80f);
            pr.offsetMin = Vector2.zero;
            pr.offsetMax = Vector2.zero;
            var pHdr = UiFactory.Label(polishBox.transform, "PH", "<b>POLISH A DIE</b>\n<size=13><color=#bae6fd>(Upgrade d6 → d8 → d10 → d12 → d20)</color></size>", 17, new Color(0.76f, 0.92f, 1f, 1f), TextAnchor.MiddleCenter, true);
            pHdr.rectTransform.anchorMin = new Vector2(0.04f, 0.85f);
            pHdr.rectTransform.anchorMax = new Vector2(0.96f, 0.98f);
            pHdr.rectTransform.offsetMin = Vector2.zero;
            pHdr.rectTransform.offsetMax = Vector2.zero;

            var pCol = new GameObject("PCol", typeof(RectTransform), typeof(VerticalLayoutGroup));
            pCol.transform.SetParent(polishBox.transform, false);
            var pcRt = pCol.GetComponent<RectTransform>();
            pcRt.anchorMin = new Vector2(0.05f, 0.04f);
            pcRt.anchorMax = new Vector2(0.95f, 0.83f);
            pcRt.offsetMin = Vector2.zero;
            pcRt.offsetMax = Vector2.zero;
            var pv = pCol.GetComponent<VerticalLayoutGroup>();
            pv.spacing = 6f; pv.childControlWidth = true; pv.childControlHeight = true; pv.childForceExpandWidth = true; pv.childForceExpandHeight = true;

            foreach (var g in session.MasterGemPouch.Where(x => x.Sides < 20).Take(6))
            {
                var gem = g;
                int nextS = ExpeditionSession.StepUpDie(gem.Sides);
                string eTag = string.IsNullOrEmpty(gem.EnchantBadge) ? "" : $" <color=#ffe08a>[{gem.EnchantBadge}]</color>";
                UiFactory.ActionButton(pCol.transform, "Pol_" + gem.InstanceId,
                    $"{gem.SpecimenName}{eTag}\n<size=13>{gem.Element}  d{gem.Sides} → <b>d{nextS}</b></size>",
                    UiFactory.ElementTintDark(gem.Element), UiFactory.ElementColor(gem.Element), 14, () =>
                    {
                        ProceduralSfx.Instance?.PlayAnvil();
                        onDone(session.ForgePolishGem(gem));
                    });
            }

            // Col 3: Enchant Die (Glass / Volatile / Twin / Growing / Loaded!)
            var enchBox = UiFactory.PanelBox(win.transform, "EnchantBox", new Color(0.13f, 0.09f, 0.06f, 0.96f), new Color(1f, 0.82f, 0.34f, 0.98f), 2f);
            var er = enchBox.GetComponent<RectTransform>();
            er.anchorMin = new Vector2(0.495f, 0.06f);
            er.anchorMax = new Vector2(0.745f, 0.80f);
            er.offsetMin = Vector2.zero;
            er.offsetMax = Vector2.zero;
            var eHdr = UiFactory.Label(enchBox.transform, "EH", "<b>✦ ENCHANT A DIE</b>\n<size=13><color=#fde68a>(Bind Glass / Twin / Growing / Volatile)</color></size>", 17, new Color(1f, 0.90f, 0.50f, 1f), TextAnchor.MiddleCenter, true);
            eHdr.rectTransform.anchorMin = new Vector2(0.04f, 0.85f);
            eHdr.rectTransform.anchorMax = new Vector2(0.96f, 0.98f);
            eHdr.rectTransform.offsetMin = Vector2.zero;
            eHdr.rectTransform.offsetMax = Vector2.zero;

            var eCol = new GameObject("ECol", typeof(RectTransform), typeof(VerticalLayoutGroup));
            eCol.transform.SetParent(enchBox.transform, false);
            var ecRt = eCol.GetComponent<RectTransform>();
            ecRt.anchorMin = new Vector2(0.05f, 0.04f);
            ecRt.anchorMax = new Vector2(0.95f, 0.83f);
            ecRt.offsetMin = Vector2.zero;
            ecRt.offsetMax = Vector2.zero;
            var ev = eCol.GetComponent<VerticalLayoutGroup>();
            ev.spacing = 6f; ev.childControlWidth = true; ev.childControlHeight = true; ev.childForceExpandWidth = true; ev.childForceExpandHeight = true;

            DieEnchant[] enchPool = { DieEnchant.Glass, DieEnchant.Volatile, DieEnchant.Twin, DieEnchant.Growing, DieEnchant.Loaded };
            string[] enchHint = { "x2 Power! Cracks on 1", "SURGE on max & max-1", "Echoes back into tray!", "Permanent +1 per SURGE", "Never rolls under half" };
            var enchTargets = session.MasterGemPouch.OrderBy(g => g.Enchant == DieEnchant.None ? 0 : 1).Take(5).ToList();
            for (int i = 0; i < enchTargets.Count; i++)
            {
                var gem = enchTargets[i];
                int eIdx = i % enchPool.Length;
                if (gem.Enchant == enchPool[eIdx]) eIdx = (eIdx + 1) % enchPool.Length;
                var ench = enchPool[eIdx];
                UiFactory.ActionButton(eCol.transform, "Ench_" + gem.InstanceId,
                    $"<b>{ench.ToString().ToUpper()}</b> → {gem.SpecimenName} (d{gem.Sides})\n<size=12><color=#fde68a>{enchHint[eIdx]}</color></size>",
                    new Color(0.20f, 0.14f, 0.08f, 0.98f), new Color(1f, 0.82f, 0.36f, 1f), 14, () =>
                    {
                        ProceduralSfx.Instance?.PlayLawSealed();
                        onDone(session.ForgeEnchantGem(gem, ench));
                    });
            }

            // Col 4: Inscribe a Rune onto any plain Word Card!
            var runeBox = UiFactory.PanelBox(win.transform, "RuneBox", new Color(0.11f, 0.09f, 0.16f, 0.96f), new Color(0.86f, 0.62f, 0.98f, 0.95f), 2f);
            var rbr = runeBox.GetComponent<RectTransform>();
            rbr.anchorMin = new Vector2(0.762f, 0.06f);
            rbr.anchorMax = new Vector2(0.975f, 0.80f);
            rbr.offsetMin = Vector2.zero;
            rbr.offsetMax = Vector2.zero;
            var rHdr = UiFactory.Label(runeBox.transform, "RH", "<b>INSCRIBE RUNE</b>\n<size=13><color=#e9d5ff>(Surge / Empower / Echo)</color></size>", 17, new Color(0.92f, 0.80f, 1f, 1f), TextAnchor.MiddleCenter, true);
            rHdr.rectTransform.anchorMin = new Vector2(0.04f, 0.85f);
            rHdr.rectTransform.anchorMax = new Vector2(0.96f, 0.98f);
            rHdr.rectTransform.offsetMin = Vector2.zero;
            rHdr.rectTransform.offsetMax = Vector2.zero;

            var rCol = new GameObject("RCol", typeof(RectTransform), typeof(VerticalLayoutGroup));
            rCol.transform.SetParent(runeBox.transform, false);
            var rcRt = rCol.GetComponent<RectTransform>();
            rcRt.anchorMin = new Vector2(0.05f, 0.04f);
            rcRt.anchorMax = new Vector2(0.95f, 0.83f);
            rcRt.offsetMin = Vector2.zero;
            rcRt.offsetMax = Vector2.zero;
            var rv = rCol.GetComponent<VerticalLayoutGroup>();
            rv.spacing = 6f; rv.childControlWidth = true; rv.childControlHeight = true; rv.childForceExpandWidth = true; rv.childForceExpandHeight = true;

            var plainWords = session.MasterWordDeck.Where(w => w.Rune == RuneId.None).Take(5).ToList();
            for (int i = 0; i < plainWords.Count; i++)
            {
                var w = plainWords[i];
                var rune = PickSmartRuneForWord(w.Word, i);
                UiFactory.ActionButton(rCol.transform, "Ins_" + w.InstanceId,
                    $"<b>{rune}</b> → {w.Word}\n<size=11><color=#e9d5ff>{SpellRules.RuneHint(rune)}</color></size>",
                    new Color(0.18f, 0.14f, 0.28f, 0.98f), new Color(0.76f, 0.62f, 0.98f, 1f), 14, () =>
                    {
                        ProceduralSfx.Instance?.PlayAnvil();
                        onDone(session.ForgeInscribeRune(w, rune));
                    });
            }
        }

        public static void RenderEvent(Transform root, ExpeditionSession session, Action<int> onChoice, Action onContinue)
        {
            UiFactory.ClearChildren(root);
            var evt = session.ActiveEvent;
            if (evt == null) return;

            var win = UiFactory.PanelBox(root, "EventWin", new Color(0.09f, 0.08f, 0.14f, 0.95f), new Color(0.68f, 0.56f, 0.96f, 1f), 3f);
            var rt = win.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0.16f, 0.14f);
            rt.anchorMax = new Vector2(0.84f, 0.86f);
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;

            var hdr = UiFactory.Label(win.transform, "Hdr", $"<b>✦ {evt.Title.ToUpper()}</b>", 30, new Color(0.95f, 0.86f, 0.58f, 1f), TextAnchor.MiddleCenter, true);
            hdr.rectTransform.anchorMin = new Vector2(0.05f, 0.82f);
            hdr.rectTransform.anchorMax = new Vector2(0.95f, 0.95f);
            hdr.rectTransform.offsetMin = Vector2.zero;
            hdr.rectTransform.offsetMax = Vector2.zero;

            var body = UiFactory.Label(win.transform, "Body",
                string.IsNullOrEmpty(session.LastEventOutcome) ? evt.Prompt : $"<b>OUTCOME:</b>\n\n<color=#a5f3fc>{session.LastEventOutcome}</color>",
                21, Color.white, TextAnchor.MiddleCenter, false);
            body.rectTransform.anchorMin = new Vector2(0.08f, 0.52f);
            body.rectTransform.anchorMax = new Vector2(0.92f, 0.80f);
            body.rectTransform.offsetMin = Vector2.zero;
            body.rectTransform.offsetMax = Vector2.zero;

            if (!string.IsNullOrEmpty(session.LastEventOutcome))
            {
                var cont = UiFactory.ActionButton(win.transform, "ContBtn", "Return to Expedition Map →",
                    new Color(0.20f, 0.40f, 0.28f, 0.98f), new Color(0.62f, 0.98f, 0.72f, 1f), 22, onContinue);
                var cRt = cont.GetComponent<RectTransform>();
                cRt.anchorMin = new Vector2(0.26f, 0.14f);
                cRt.anchorMax = new Vector2(0.74f, 0.30f);
                cRt.offsetMin = Vector2.zero;
                cRt.offsetMax = Vector2.zero;
                return;
            }

            var col = new GameObject("Choices", typeof(RectTransform), typeof(VerticalLayoutGroup));
            col.transform.SetParent(win.transform, false);
            var clRt = col.GetComponent<RectTransform>();
            clRt.anchorMin = new Vector2(0.08f, 0.08f);
            clRt.anchorMax = new Vector2(0.92f, 0.50f);
            clRt.offsetMin = Vector2.zero;
            clRt.offsetMax = Vector2.zero;
            var v = col.GetComponent<VerticalLayoutGroup>();
            v.spacing = 12f; v.childControlWidth = true; v.childControlHeight = true; v.childForceExpandWidth = true; v.childForceExpandHeight = true;

            for (int i = 0; i < evt.Choices.Count; i++)
            {
                int idx = i;
                var ch = evt.Choices[i];
                Color border = ch.AccentElement.HasValue ? UiFactory.ElementColor(ch.AccentElement.Value) : new Color(0.68f, 0.62f, 0.82f, 1f);
                Color bg = ch.AccentElement.HasValue ? UiFactory.ElementTintDark(ch.AccentElement.Value) : new Color(0.15f, 0.13f, 0.21f, 0.96f);
                UiFactory.ActionButton(col.transform, "Choice_" + idx,
                    $"<b>{ch.Label}</b>\n<size=15><color=#e2e8f0>{ch.Description}</color></size>",
                    bg, border, 18, () => { ProceduralSfx.Instance?.PlayLawSealed(); onChoice(idx); });
            }
        }

        public static void RenderMerchant(Transform root, ExpeditionSession session, Action<string> onBuy, Action onLeave)
        {
            UiFactory.ClearChildren(root);
            var win = UiFactory.PanelBox(root, "ShopWin", new Color(0.09f, 0.08f, 0.13f, 0.95f), new Color(0.96f, 0.78f, 0.32f, 1f), 3f);
            var rt = win.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0.10f, 0.12f);
            rt.anchorMax = new Vector2(0.90f, 0.88f);
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;

            var hdr = UiFactory.Label(win.transform, "Hdr",
                $"<b>RELIC & GEMSTONE MERCHANT</b>   ·   <color=#ffe07a>Your Gold: {session.Gold}g</color>",
                28, new Color(1f, 0.90f, 0.56f, 1f), TextAnchor.MiddleCenter, true);
            hdr.rectTransform.anchorMin = new Vector2(0.05f, 0.84f);
            hdr.rectTransform.anchorMax = new Vector2(0.95f, 0.96f);
            hdr.rectTransform.offsetMin = Vector2.zero;
            hdr.rectTransform.offsetMax = Vector2.zero;

            var row = new GameObject("ShopRow", typeof(RectTransform), typeof(HorizontalLayoutGroup));
            row.transform.SetParent(win.transform, false);
            var rRt = row.GetComponent<RectTransform>();
            rRt.anchorMin = new Vector2(0.04f, 0.24f);
            rRt.anchorMax = new Vector2(0.96f, 0.80f);
            rRt.offsetMin = Vector2.zero;
            rRt.offsetMax = Vector2.zero;
            var h = row.GetComponent<HorizontalLayoutGroup>();
            h.spacing = 16f; h.childControlWidth = true; h.childControlHeight = true; h.childForceExpandWidth = true; h.childForceExpandHeight = true;

            foreach (var offer in session.CurrentShop)
            {
                var off = offer;
                bool canAfford = !off.Purchased && session.Gold >= off.Price;
                Color border = off.Purchased ? Color.gray : (canAfford ? new Color(1f, 0.82f, 0.34f, 1f) : new Color(0.45f, 0.35f, 0.35f, 0.8f));
                Color bg = off.Gem != null ? UiFactory.ElementTintDark(off.Gem.Element) : new Color(0.14f, 0.12f, 0.19f, 0.96f);
                var btn = UiFactory.ActionButton(row.transform, off.Id,
                    $"<b>{off.Title}</b>\n\n<size=15>{off.Subtitle}</size>\n\n<color=#ffe07a><b>{(off.Purchased ? "SOLD" : $"{off.Price} GOLD")}</b></color>",
                    bg, border, 18, () => onBuy(off.Id));
                btn.interactable = canAfford;
            }

            var leaveBtn = UiFactory.ActionButton(win.transform, "LeaveShop", "Leave Merchant → Map",
                new Color(0.18f, 0.28f, 0.42f, 0.98f), new Color(0.60f, 0.82f, 1f, 1f), 20, onLeave);
            var lRt = leaveBtn.GetComponent<RectTransform>();
            lRt.anchorMin = new Vector2(0.34f, 0.06f);
            lRt.anchorMax = new Vector2(0.66f, 0.17f);
            lRt.offsetMin = Vector2.zero;
            lRt.offsetMax = Vector2.zero;
        }

        public static void RenderCodexModal(Transform modalRoot, Action onClose)
        {
            var dim = UiFactory.Panel(modalRoot, "CodexDim", new Color(0f, 0f, 0f, 0.80f), Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero, rounded: false);
            var win = UiFactory.PanelBox(dim.transform, "CodexWin", new Color(0.08f, 0.07f, 0.13f, 0.98f), new Color(0.88f, 0.74f, 0.38f, 1f), 3f);
            var rt = win.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0.08f, 0.08f);
            rt.anchorMax = new Vector2(0.92f, 0.92f);
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;

            var hdr = UiFactory.Label(win.transform, "Hdr", "<b>ALCHEMY CODEX · 10 PAIR REACTIONS, 5 DIE ENCHANTMENTS & STATUS RULES</b>", 21, new Color(1f, 0.88f, 0.54f, 1f), TextAnchor.MiddleLeft, true);
            hdr.rectTransform.anchorMin = new Vector2(0.03f, 0.90f);
            hdr.rectTransform.anchorMax = new Vector2(0.84f, 0.98f);
            hdr.rectTransform.offsetMin = Vector2.zero;
            hdr.rectTransform.offsetMax = Vector2.zero;

            var close = UiFactory.ActionButton(win.transform, "Close", "Close [C]", new Color(0.32f, 0.14f, 0.14f, 1f), new Color(0.9f, 0.5f, 0.5f, 1f), 18, onClose);
            var cRt = close.GetComponent<RectTransform>();
            cRt.anchorMin = new Vector2(0.86f, 0.90f);
            cRt.anchorMax = new Vector2(0.97f, 0.97f);
            cRt.offsetMin = Vector2.zero;
            cRt.offsetMax = Vector2.zero;

            // Left: All 10 Pair Reactions
            var leftLines = new List<string>();
            for (int a = 0; a < 5; a++)
            {
                for (int b = a + 1; b < 5; b++)
                {
                    var r = CatalogInfo.GetPairReaction((Element)a, (Element)b);
                    leftLines.Add($"<color=#ffe08a><b>{(Element)a} + {(Element)b} → {CatalogInfo.ReactionName(r)}</b></color>\n<size=14>{CatalogInfo.ReactionSummary(r)}</size>");
                }
            }
            var leftLbl = UiFactory.Label(win.transform, "LeftCodex", "<b>THE 10 ELEMENTAL PAIR REACTIONS</b>\n\n" + string.Join("\n", leftLines), 16, Color.white, TextAnchor.UpperLeft, false);
            leftLbl.rectTransform.anchorMin = new Vector2(0.03f, 0.04f);
            leftLbl.rectTransform.anchorMax = new Vector2(0.51f, 0.88f);
            leftLbl.rectTransform.offsetMin = Vector2.zero;
            leftLbl.rectTransform.offsetMax = Vector2.zero;

            // Right: 5 Balatro-Grade Die Enchantments + 3 Status Curves + Alchemy Chain
            var enchLines = new List<string>();
            foreach (DieEnchant de in Enum.GetValues(typeof(DieEnchant)))
            {
                if (de == DieEnchant.None) continue;
                enchLines.Add($"<color=#fde68a><b>✦ {CatalogInfo.EnchantDescription(de)}</b></color>");
            }
            string rightBody =
                "<b>5 GEMSTONE DIE ENCHANTMENTS</b>\n" + string.Join("\n", enchLines) +
                "\n\n<b>3 ELEMENTAL STATUSES</b>\n" +
                "<color=#ff7043><b>BURN:</b></color> Spikes at turn start, then halves (10 → 5 → 2). Detonated by Catalyze!\n" +
                "<color=#64b5f6><b>CHILL:</b></color> Reduces outgoing damage & triggers <b>★ SHATTER x1.5 ★</b> on next hit!\n" +
                "<color=#ce93d8><b>ROT:</b></color> Ignores Ward & escalates +2 every turn! Detonated by Catalyze!\n\n" +
                "<b>SURGE & ALCHEMY CHAIN</b>\n" +
                "<size=14>• Rolling a die's max face triggers <b>★ SURGE (x1.5 power)</b>! Amplify boosts tray dice mid-turn to force SURGEs.\n" +
                "• Each spell cast this turn adds <b>+1 Alchemy Chain</b> power to the next spell.\n" +
                "• Right-Click any die in your tray to <b>LOCK</b> its face across Rerolls & Turns.</size>";

            var rightLbl = UiFactory.Label(win.transform, "RightCodex", rightBody, 15, Color.white, TextAnchor.UpperLeft, false);
            rightLbl.rectTransform.anchorMin = new Vector2(0.54f, 0.04f);
            rightLbl.rectTransform.anchorMax = new Vector2(0.97f, 0.88f);
            rightLbl.rectTransform.offsetMin = Vector2.zero;
            rightLbl.rectTransform.offsetMax = Vector2.zero;
        }

        private static void DrawDottedPath(Transform parent, Vector2 a, Vector2 b, Color color, float dotSize)
        {
            Vector2 delta = b - a;
            float dist = delta.magnitude;
            int dots = Mathf.Max(4, (int)(dist / 22f));
            for (int i = 1; i < dots; i++)
            {
                float u = i / (float)dots;
                var go = new GameObject("Dot", typeof(RectTransform), typeof(Image));
                go.transform.SetParent(parent, false);
                var rt = go.GetComponent<RectTransform>();
                rt.anchorMin = new Vector2(0.5f, 0.5f);
                rt.anchorMax = new Vector2(0.5f, 0.5f);
                rt.sizeDelta = new Vector2(dotSize, dotSize);
                rt.anchoredPosition = Vector2.Lerp(a, b, u);
                var img = go.GetComponent<Image>();
                img.sprite = ProceduralArt.CircleSprite(32, softGlow: false);
                img.color = color;
                img.raycastTarget = false;
            }
        }

        private static RuneId PickSmartRuneForWord(WordId word, int index)
        {
            switch (word)
            {
                case WordId.Cleave: return (index % 2 == 0) ? RuneId.Surge : RuneId.Pierce;
                case WordId.Ward: return (index % 2 == 0) ? RuneId.Echo : RuneId.Focus;
                case WordId.Amplify:
                case WordId.Transmute:
                case WordId.Mirror: return (index % 2 == 0) ? RuneId.Echo : RuneId.Empower;
                case WordId.Hex: return (index % 2 == 0) ? RuneId.Fork : RuneId.Focus;
                case WordId.Nova: return RuneId.Empower;
                default:
                    RuneId[] atk = { RuneId.Surge, RuneId.Fork, RuneId.Pierce, RuneId.Focus, RuneId.Empower };
                    return atk[index % atk.Length];
            }
        }

        private static Color MapNodeColor(MapNodeType t)
        {
            switch (t)
            {
                case MapNodeType.Skirmish: return new Color(0.90f, 0.36f, 0.28f, 1f);
                case MapNodeType.RivalWizard: return new Color(0.76f, 0.36f, 0.96f, 1f);
                case MapNodeType.Forge: return new Color(1f, 0.64f, 0.22f, 1f);
                case MapNodeType.Event: return new Color(0.32f, 0.78f, 0.96f, 1f);
                case MapNodeType.Merchant: return new Color(0.98f, 0.82f, 0.28f, 1f);
                case MapNodeType.Boss: return new Color(1f, 0.28f, 0.36f, 1f);
                default: return Color.white;
            }
        }
    }
}
