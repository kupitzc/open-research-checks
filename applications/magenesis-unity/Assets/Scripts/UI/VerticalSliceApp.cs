using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Magenesis.Core;

namespace Magenesis.UI
{
    /// <summary>
    /// Magenesis v0.5.0 ("Dice-Forged Alchemy") Expedition Controller:
    /// Title Menu -> Wizard Origin Select -> 7-Row Branching Map -> Wide-Open Wizard Duel Arena,
    /// 4-Craft Arcane Forge (d6..d20 Polish & Balatro-grade Enchantments), Alchemy Events, Merchant & Archmage Boss.
    /// </summary>
    public class VerticalSliceApp : MonoBehaviour
    {
        private RunScreen _activeScreen = RunScreen.Title;
        private ExpeditionSession _session;

        private WordCard _selectedWord;
        private readonly List<GemDie> _selectedGems = new List<GemDie>();
        private int _selectedEnemyIndex = 0;

        private bool _isAnimating;
        private bool _showHelpModal;
        private bool _showCodexModal;
        private bool _isDraggingDie;
        private int _seedCounter = 20261204;

        // Core Canvas Layers
        private Canvas _canvas;
        private RectTransform _arenaRoot;
        private RawImage _backdrop;
        private AmbientParticleField _ambientParticles;
        private GameObject _tabletopFloor;
        private GameObject _tabletopTrim;

        // Top HUD (hidden on Title & Origin)
        private GameObject _topBar;
        private Text _topTitle;
        private Text _relicsLabel;
        private Text _muteLabel;

        // Screen Containers
        private GameObject _combatRoot;
        private Transform _adventureRoot;

        // Combat Elements
        private Transform _playerAnchor;
        private RectTransform _playerVisualRt;
        private FigureRig _playerRig;
        private Transform _clashCenterAnchor;
        private Transform _enemiesAnchor;
        private readonly List<RectTransform> _enemyVisualRts = new List<RectTransform>();
        private readonly List<FigureRig> _enemyRigs = new List<FigureRig>();

        private Transform _castRibbonContainer;
        private Transform _handFanContainer;
        private Transform _diceTrayContainer;
        private Button _rerollBtn;
        private Text _rerollBtnLabel;
        private GameObject _tooltipBox;
        private Text _tooltipLabel;
        private Text _deckPileLabel;
        private Text _pouchPileLabel;
        private Button _endTurnBtn;

        private RectTransform _fxRoot;
        private ArenaFx _fx;
        private Transform _modalRoot;

        private void Start()
        {
            Application.targetFrameRate = 60;
            EnsureEventSystem();
            if (ProceduralSfx.Instance == null)
                gameObject.AddComponent<ProceduralSfx>();

            BuildShell();
            RefreshAll();

            // Automated GPU screenshot capture hook for visual QA (--shot-suite <dir>)
            var args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == "--shot-suite")
                {
                    StartCoroutine(CaptureSuiteAndQuit(args[i + 1]));
                    break;
                }
            }
        }

        private IEnumerator CaptureSuiteAndQuit(string outDir)
        {
            System.IO.Directory.CreateDirectory(outDir);

            // 1. Title Screen
            _activeScreen = RunScreen.Title;
            RefreshAll();
            yield return new WaitForSecondsRealtime(0.45f);
            ScreenCapture.CaptureScreenshot(System.IO.Path.Combine(outDir, "01_title.png"));
            yield return new WaitForSecondsRealtime(0.35f);

            // 2. Origin Select Screen
            _activeScreen = RunScreen.OriginSelect;
            RefreshAll();
            yield return new WaitForSecondsRealtime(0.40f);
            ScreenCapture.CaptureScreenshot(System.IO.Path.Combine(outDir, "02_origin.png"));
            yield return new WaitForSecondsRealtime(0.35f);

            // 3. Branching Adventure Map
            BeginExpedition(WizardOriginId.PyreWeaver, _seedCounter);
            yield return new WaitForSecondsRealtime(0.45f);
            ScreenCapture.CaptureScreenshot(System.IO.Path.Combine(outDir, "03_map.png"));
            yield return new WaitForSecondsRealtime(0.35f);

            // 4. Arcane Forge (4-craft Polish / Enchant / Inscribe / Rest)
            var forgeNode = _session.Map.Nodes.First(n => n.Type == MapNodeType.Forge);
            forgeNode.Available = true;
            _session.EnterNode(forgeNode.Id);
            _activeScreen = _session.Screen;
            RefreshAll();
            yield return new WaitForSecondsRealtime(0.40f);
            ScreenCapture.CaptureScreenshot(System.IO.Path.Combine(outDir, "04_forge.png"));
            yield return new WaitForSecondsRealtime(0.35f);

            // 5. Archmage Boss Duel Showcase (Dual-die Boss Intent, Enchanted Dice, SURGE, LOCKED, Chill Shatter & NOVA Pair Reaction!)
            var bossNode = _session.Map.Nodes.First(n => n.Type == MapNodeType.Boss);
            bossNode.Available = true;
            _session.AddRelic(RelicId.AlchemistsMortar);
            _session.AddRelic(RelicId.GlassCrown);
            _session.EnterNode(bossNode.Id);
            _activeScreen = _session.Screen;

            var eng = _session.CurrentCombat;
            eng.Enemies[0].Chill = 2;
            eng.Enemies[0].Burn = 6;
            eng.Enemies[0].Hp = 64;

            // Ensure NOVA is in hand & tray showcases Glass, Volatile SURGE, Growing, Twin & Locked dice!
            var nova = eng.WordHand.FirstOrDefault(w => w.Word == WordId.Nova)
                       ?? eng.WordDrawPile.FirstOrDefault(w => w.Word == WordId.Nova);
            if (nova != null && !eng.WordHand.Contains(nova))
            {
                eng.WordDrawPile.Remove(nova);
                if (eng.WordHand.Count >= 5) eng.WordHand.RemoveAt(eng.WordHand.Count - 1);
                eng.WordHand.Insert(2, nova);
            }
            if (eng.GemTray.Count >= 5)
            {
                eng.GemTray[0].Element = Element.Fire; eng.GemTray[0].Sides = 8; eng.GemTray[0].Enchant = DieEnchant.Volatile; eng.GemTray[0].RolledValue = 8;
                eng.GemTray[1].Element = Element.Frost; eng.GemTray[1].Sides = 8; eng.GemTray[1].Enchant = DieEnchant.Glass; eng.GemTray[1].RolledValue = 6;
                eng.GemTray[2].Element = Element.Verdure; eng.GemTray[2].Sides = 8; eng.GemTray[2].Enchant = DieEnchant.Growing; eng.GemTray[2].GrowthBonus = 3; eng.GemTray[2].RolledValue = 7; eng.GemTray[2].IsLocked = true;
                eng.GemTray[3].Element = Element.Void; eng.GemTray[3].Sides = 6; eng.GemTray[3].Enchant = DieEnchant.Twin; eng.GemTray[3].RolledValue = 5; eng.GemTray[3].TurnTempBonus = 2;
                eng.GemTray[4].Element = Element.Radiance; eng.GemTray[4].Sides = 6; eng.GemTray[4].Enchant = DieEnchant.Loaded; eng.GemTray[4].RolledValue = 4;

                _selectedWord = nova ?? eng.WordHand[0];
                _selectedGems.Clear();
                _selectedGems.Add(eng.GemTray[0]);
                _selectedGems.Add(eng.GemTray[1]);
            }
            RefreshAll();
            yield return new WaitForSecondsRealtime(0.45f);
            ScreenCapture.CaptureScreenshot(System.IO.Path.Combine(outDir, "05_combat_boss.png"));
            yield return new WaitForSecondsRealtime(0.45f);
            Application.Quit();
        }

        private void Update()
        {
            if (_isAnimating) return;

            if (Input.GetKeyDown(KeyCode.Escape))
            {
                if (_showCodexModal || _showHelpModal)
                {
                    _showCodexModal = false;
                    _showHelpModal = false;
                    RefreshAll();
                    return;
                }
                if (_activeScreen == RunScreen.Combat) ClearSelection();
            }

            if (_activeScreen == RunScreen.Combat && _session != null && _session.CurrentCombat != null)
            {
                if (!_showHelpModal && !_showCodexModal && _session.CurrentCombat.State == Outcome.InProgress)
                {
                    if (Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.Return))
                        TryCastSelected();
                    else if (Input.GetKeyDown(KeyCode.R))
                        OnRerollDice();
                    else if (Input.GetKeyDown(KeyCode.E))
                        OnEndTurn();
                }
            }

            if (Input.GetKeyDown(KeyCode.C))
            {
                _showCodexModal = !_showCodexModal;
                _showHelpModal = false;
                RefreshAll();
            }
            if (Input.GetKeyDown(KeyCode.F1))
            {
                _showHelpModal = !_showHelpModal;
                _showCodexModal = false;
                RefreshAll();
            }
        }

        private void EnsureEventSystem()
        {
            if (FindFirstObjectByType<EventSystem>() == null)
            {
                var es = new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
                DontDestroyOnLoad(es);
            }
        }

        private void BeginExpedition(WizardOriginId origin, int seed)
        {
            _isAnimating = false;
            _session = new ExpeditionSession(seed, origin);
            _activeScreen = RunScreen.Map;
            _selectedWord = null;
            _selectedGems.Clear();
            _selectedEnemyIndex = 0;
            _showHelpModal = false;
            _showCodexModal = false;
            ProceduralSfx.Instance?.PlayLawSealed();
            RefreshAll();
        }

        private void BuildShell()
        {
            var canvasGo = new GameObject("MagenesisCanvas", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            _canvas = canvasGo.GetComponent<Canvas>();
            _canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = canvasGo.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080);
            scaler.matchWidthOrHeight = 0.5f;

            var arenaGo = new GameObject("ArenaRoot", typeof(RectTransform));
            arenaGo.transform.SetParent(_canvas.transform, false);
            _arenaRoot = arenaGo.GetComponent<RectTransform>();
            UiFactory.Stretch(_arenaRoot);

            // Painted World Backdrop
            var bgGo = new GameObject("Backdrop", typeof(RectTransform), typeof(RawImage));
            bgGo.transform.SetParent(_arenaRoot, false);
            _backdrop = bgGo.GetComponent<RawImage>();
            _backdrop.raycastTarget = false;
            UiFactory.Stretch(_backdrop.rectTransform);

            var shade = UiFactory.Panel(_arenaRoot, "Shade", new Color(0.03f, 0.03f, 0.07f, 0.44f),
                Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero, rounded: false);
            shade.GetComponent<Image>().raycastTarget = false;

            // Continuous Living Biome Particles right over the painted world!
            var partGo = new GameObject("AmbientParticles", typeof(RectTransform));
            partGo.transform.SetParent(_arenaRoot, false);
            UiFactory.Stretch(partGo.GetComponent<RectTransform>());
            _ambientParticles = partGo.AddComponent<AmbientParticleField>();

            // Combat Tabletop Surface (toggled visible only in Combat)
            _tabletopFloor = UiFactory.Panel(_arenaRoot, "TabletopSurface", new Color(0.06f, 0.05f, 0.09f, 0.90f),
                new Vector2(0f, 0f), new Vector2(1f, 0.34f), Vector2.zero, Vector2.zero, rounded: false);
            _tabletopFloor.GetComponent<Image>().raycastTarget = false;

            _tabletopTrim = UiFactory.Panel(_arenaRoot, "TableTrim", new Color(0.84f, 0.68f, 0.32f, 0.68f),
                new Vector2(0f, 0.338f), new Vector2(1f, 0.342f), Vector2.zero, Vector2.zero, rounded: false);
            _tabletopTrim.GetComponent<Image>().raycastTarget = false;

            // Adventure Screen Root (Title / Origin / Map / Forge / Event / Shop)
            var advGo = new GameObject("AdventureRoot", typeof(RectTransform));
            advGo.transform.SetParent(_arenaRoot, false);
            UiFactory.Stretch(advGo.GetComponent<RectTransform>());
            _adventureRoot = advGo.transform;

            // Combat Screen Root
            _combatRoot = new GameObject("CombatRoot", typeof(RectTransform));
            _combatRoot.transform.SetParent(_arenaRoot, false);
            UiFactory.Stretch(_combatRoot.GetComponent<RectTransform>());
            BuildCombatContainers();

            // Persistent Top Run Bar (hidden on Title & Origin)
            _topBar = UiFactory.Panel(_arenaRoot, "TopBar", new Color(0.05f, 0.04f, 0.08f, 0.86f),
                new Vector2(0f, 0.935f), new Vector2(1f, 1f), Vector2.zero, Vector2.zero, rounded: false);

            _topTitle = UiFactory.Label(_topBar.transform, "ArenaTitle", "MAGENESIS", 20, new Color(0.98f, 0.90f, 0.68f, 1f), TextAnchor.MiddleLeft, true);
            _topTitle.rectTransform.anchorMin = new Vector2(0.015f, 0f);
            _topTitle.rectTransform.anchorMax = new Vector2(0.37f, 1f);
            _topTitle.rectTransform.offsetMin = Vector2.zero;
            _topTitle.rectTransform.offsetMax = Vector2.zero;

            _relicsLabel = UiFactory.Label(_topBar.transform, "RelicsLbl", "", 15, new Color(0.95f, 0.86f, 0.56f, 1f), TextAnchor.MiddleLeft, true);
            _relicsLabel.rectTransform.anchorMin = new Vector2(0.375f, 0f);
            _relicsLabel.rectTransform.anchorMax = new Vector2(0.625f, 1f);
            _relicsLabel.rectTransform.offsetMin = Vector2.zero;
            _relicsLabel.rectTransform.offsetMax = Vector2.zero;

            var topBtns = new GameObject("TopBtns", typeof(RectTransform), typeof(HorizontalLayoutGroup));
            topBtns.transform.SetParent(_topBar.transform, false);
            var tbRt = topBtns.GetComponent<RectTransform>();
            tbRt.anchorMin = new Vector2(0.63f, 0.14f);
            tbRt.anchorMax = new Vector2(0.988f, 0.86f);
            tbRt.offsetMin = Vector2.zero;
            tbRt.offsetMax = Vector2.zero;
            var tbH = topBtns.GetComponent<HorizontalLayoutGroup>();
            tbH.spacing = 8f;
            tbH.childControlWidth = true; tbH.childControlHeight = true;
            tbH.childForceExpandWidth = false; tbH.childForceExpandHeight = true;
            tbH.childAlignment = TextAnchor.MiddleRight;

            var codexBtn = UiFactory.ActionButton(topBtns.transform, "CodexBtn", "✦ Alchemy Codex [C]",
                new Color(0.24f, 0.15f, 0.36f, 0.96f), new Color(0.96f, 0.80f, 0.36f, 1f), 16, () =>
                {
                    if (_isAnimating) return;
                    _showCodexModal = !_showCodexModal;
                    _showHelpModal = false;
                    RefreshAll();
                });
            codexBtn.gameObject.AddComponent<LayoutElement>().preferredWidth = 220f;

            var helpBtn = UiFactory.ActionButton(topBtns.transform, "HelpBtn", "? [F1]",
                new Color(0.14f, 0.18f, 0.28f, 0.92f), new Color(0.56f, 0.78f, 0.98f, 0.92f), 15, () =>
                {
                    if (_isAnimating) return;
                    _showHelpModal = !_showHelpModal;
                    _showCodexModal = false;
                    RefreshAll();
                });
            helpBtn.gameObject.AddComponent<LayoutElement>().preferredWidth = 74f;

            var muteBtn = UiFactory.ActionButton(topBtns.transform, "MuteBtn", "Audio: ON",
                new Color(0.14f, 0.15f, 0.20f, 0.92f), new Color(0.45f, 0.50f, 0.60f, 0.9f), 15, () =>
                {
                    if (ProceduralSfx.Instance != null)
                        ProceduralSfx.Instance.Muted = !ProceduralSfx.Instance.Muted;
                    _muteLabel.text = (ProceduralSfx.Instance != null && ProceduralSfx.Instance.Muted) ? "Audio: OFF" : "Audio: ON";
                });
            muteBtn.gameObject.AddComponent<LayoutElement>().preferredWidth = 108f;
            _muteLabel = muteBtn.GetComponentInChildren<Text>();

            var menuBtn = UiFactory.ActionButton(topBtns.transform, "MenuBtn", "Menu",
                new Color(0.22f, 0.14f, 0.16f, 0.92f), new Color(0.76f, 0.44f, 0.38f, 0.9f), 15, () =>
                {
                    if (_isAnimating) return;
                    _activeScreen = RunScreen.Title;
                    _showHelpModal = false; _showCodexModal = false;
                    RefreshAll();
                });
            menuBtn.gameObject.AddComponent<LayoutElement>().preferredWidth = 82f;

            // FX Overlay Layer
            var fxGo = new GameObject("FxLayer", typeof(RectTransform));
            fxGo.transform.SetParent(_canvas.transform, false);
            _fxRoot = fxGo.GetComponent<RectTransform>();
            UiFactory.Stretch(_fxRoot);
            _fx = gameObject.AddComponent<ArenaFx>();
            _fx.Init(_fxRoot, _arenaRoot);

            // Modal Layer above FX
            var modalGo = new GameObject("ModalRoot", typeof(RectTransform));
            modalGo.transform.SetParent(_canvas.transform, false);
            UiFactory.Stretch(modalGo.GetComponent<RectTransform>());
            _modalRoot = modalGo.transform;
        }

        private void BuildCombatContainers()
        {
            // Wide-open Wizard-vs-Wizard Duel Arena!
            var pZone = new GameObject("PlayerZone", typeof(RectTransform));
            pZone.transform.SetParent(_combatRoot.transform, false);
            var pRt = pZone.GetComponent<RectTransform>();
            pRt.anchorMin = new Vector2(0.04f, 0.415f);
            pRt.anchorMax = new Vector2(0.32f, 0.915f);
            pRt.offsetMin = Vector2.zero; pRt.offsetMax = Vector2.zero;
            _playerAnchor = pZone.transform;

            // Center Alchemy Clash & Chain Callout Stage (clean open space!)
            var cZone = new GameObject("ClashCenterZone", typeof(RectTransform));
            cZone.transform.SetParent(_combatRoot.transform, false);
            var cRt = cZone.GetComponent<RectTransform>();
            cRt.anchorMin = new Vector2(0.33f, 0.47f);
            cRt.anchorMax = new Vector2(0.58f, 0.90f);
            cRt.offsetMin = Vector2.zero; cRt.offsetMax = Vector2.zero;
            _clashCenterAnchor = cZone.transform;

            // Right Duelist / Enemy Stage (wide enough for 2 foes side-by-side or 1 towering Archmage Boss!)
            var eZone = new GameObject("EnemyZone", typeof(RectTransform));
            eZone.transform.SetParent(_combatRoot.transform, false);
            var eRt = eZone.GetComponent<RectTransform>();
            eRt.anchorMin = new Vector2(0.585f, 0.415f);
            eRt.anchorMax = new Vector2(0.975f, 0.92f);
            eRt.offsetMin = Vector2.zero; eRt.offsetMax = Vector2.zero;
            _enemiesAnchor = eZone.transform;

            // Cast Ribbon right along the tabletop edge
            var ribbonZone = new GameObject("CastRibbonZone", typeof(RectTransform));
            ribbonZone.transform.SetParent(_combatRoot.transform, false);
            var rbRt = ribbonZone.GetComponent<RectTransform>();
            rbRt.anchorMin = new Vector2(0.14f, 0.340f);
            rbRt.anchorMax = new Vector2(0.86f, 0.412f);
            rbRt.offsetMin = Vector2.zero; rbRt.offsetMax = Vector2.zero;
            _castRibbonContainer = ribbonZone.transform;

            var deckBadge = UiFactory.PanelBox(_combatRoot.transform, "DeckBadge", new Color(0.11f, 0.09f, 0.15f, 0.95f), new Color(0.68f, 0.56f, 0.34f, 0.9f), 2f);
            var dbRt = deckBadge.GetComponent<RectTransform>();
            dbRt.anchorMin = new Vector2(0.012f, 0.03f);
            dbRt.anchorMax = new Vector2(0.088f, 0.25f);
            dbRt.offsetMin = Vector2.zero; dbRt.offsetMax = Vector2.zero;
            _deckPileLabel = UiFactory.Label(deckBadge.transform, "DeckTxt", "DECK", 15, new Color(0.94f, 0.88f, 0.74f, 1f), TextAnchor.MiddleCenter, true);
            UiFactory.Stretch(_deckPileLabel.rectTransform, 6, 6);

            var handZone = new GameObject("HandFanZone", typeof(RectTransform));
            handZone.transform.SetParent(_combatRoot.transform, false);
            var hRt = handZone.GetComponent<RectTransform>();
            hRt.anchorMin = new Vector2(0.095f, 0.01f);
            hRt.anchorMax = new Vector2(0.595f, 0.32f);
            hRt.offsetMin = Vector2.zero; hRt.offsetMax = Vector2.zero;
            _handFanContainer = handZone.transform;

            var trayFrame = UiFactory.PanelBox(_combatRoot.transform, "VelvetTray", new Color(0.08f, 0.11f, 0.16f, 0.94f), new Color(0.42f, 0.62f, 0.80f, 0.88f), 2f);
            var trRt = trayFrame.GetComponent<RectTransform>();
            trRt.anchorMin = new Vector2(0.602f, 0.022f);
            trRt.anchorMax = new Vector2(0.896f, 0.315f);
            trRt.offsetMin = Vector2.zero; trRt.offsetMax = Vector2.zero;

            var trayTitle = UiFactory.Label(trayFrame.transform, "TrayTitle",
                "GEMSTONE DICE TRAY  <color=#8ecae6>(Drag · Right-Click Lock)</color>",
                13, new Color(0.88f, 0.94f, 1f, 1f), TextAnchor.MiddleLeft, true);
            trayTitle.rectTransform.anchorMin = new Vector2(0.03f, 0.84f);
            trayTitle.rectTransform.anchorMax = new Vector2(0.73f, 0.97f);
            trayTitle.rectTransform.offsetMin = Vector2.zero; trayTitle.rectTransform.offsetMax = Vector2.zero;

            _rerollBtn = UiFactory.ActionButton(trayFrame.transform, "RerollBtn", "REROLL [R] (1)",
                new Color(0.24f, 0.18f, 0.34f, 0.98f), new Color(0.84f, 0.68f, 1f, 1f), 12, OnRerollDice);
            var rrRt = _rerollBtn.GetComponent<RectTransform>();
            rrRt.anchorMin = new Vector2(0.735f, 0.845f);
            rrRt.anchorMax = new Vector2(0.98f, 0.968f);
            rrRt.offsetMin = Vector2.zero; rrRt.offsetMax = Vector2.zero;
            _rerollBtnLabel = _rerollBtn.GetComponentInChildren<Text>();

            var diceZone = new GameObject("DiceContainer", typeof(RectTransform));
            diceZone.transform.SetParent(trayFrame.transform, false);
            var dzRt = diceZone.GetComponent<RectTransform>();
            dzRt.anchorMin = new Vector2(0.02f, 0.03f);
            dzRt.anchorMax = new Vector2(0.98f, 0.83f);
            dzRt.offsetMin = Vector2.zero; dzRt.offsetMax = Vector2.zero;
            _diceTrayContainer = diceZone.transform;

            // Floating Compact Hover Tooltip Pill (hidden until hover)
            _tooltipBox = UiFactory.PanelBox(_combatRoot.transform, "HoverTooltip", new Color(0.06f, 0.06f, 0.10f, 0.96f), new Color(0.92f, 0.78f, 0.40f, 0.96f), 2f);
            var ttRt = _tooltipBox.GetComponent<RectTransform>();
            ttRt.anchorMin = new Vector2(0.22f, 0.418f);
            ttRt.anchorMax = new Vector2(0.78f, 0.468f);
            ttRt.offsetMin = Vector2.zero; ttRt.offsetMax = Vector2.zero;
            _tooltipBox.GetComponent<Image>().raycastTarget = false;
            _tooltipLabel = UiFactory.Label(_tooltipBox.transform, "TT", "", 14, new Color(0.96f, 0.94f, 0.88f, 1f), TextAnchor.MiddleCenter, true);
            _tooltipLabel.raycastTarget = false;
            UiFactory.Stretch(_tooltipLabel.rectTransform, 10, 4);
            _tooltipBox.SetActive(false);

            var pouchBadge = UiFactory.PanelBox(_combatRoot.transform, "PouchBadge", new Color(0.09f, 0.11f, 0.16f, 0.95f), new Color(0.42f, 0.62f, 0.78f, 0.85f), 2f);
            var pbRt = pouchBadge.GetComponent<RectTransform>();
            pbRt.anchorMin = new Vector2(0.903f, 0.175f);
            pbRt.anchorMax = new Vector2(0.988f, 0.315f);
            pbRt.offsetMin = Vector2.zero; pbRt.offsetMax = Vector2.zero;
            _pouchPileLabel = UiFactory.Label(pouchBadge.transform, "PouchTxt", "POUCH", 15, new Color(0.80f, 0.92f, 1f, 1f), TextAnchor.MiddleCenter, true);
            UiFactory.Stretch(_pouchPileLabel.rectTransform, 6, 4);

            _endTurnBtn = UiFactory.ActionButton(_combatRoot.transform, "EndTurnBtn", "END\nTURN\n<size=14>[E]</size>",
                new Color(0.18f, 0.30f, 0.48f, 0.98f), new Color(0.62f, 0.84f, 1f, 1f), 20, OnEndTurn);
            var etRt = _endTurnBtn.GetComponent<RectTransform>();
            etRt.anchorMin = new Vector2(0.903f, 0.022f);
            etRt.anchorMax = new Vector2(0.988f, 0.162f);
            etRt.offsetMin = Vector2.zero; etRt.offsetMax = Vector2.zero;
        }

        private void RefreshAll()
        {
            if (_session != null && _activeScreen != RunScreen.Title && _activeScreen != RunScreen.OriginSelect)
                _activeScreen = _session.Screen;

            bool inCombat = _activeScreen == RunScreen.Combat && _session != null && _session.CurrentCombat != null;
            bool showTop = _activeScreen != RunScreen.Title && _activeScreen != RunScreen.OriginSelect && _session != null;

            _topBar.SetActive(showTop);
            _combatRoot.SetActive(inCombat);
            _tabletopFloor.SetActive(inCombat);
            _tabletopTrim.SetActive(inCombat);
            _adventureRoot.gameObject.SetActive(!inCombat);

            string biome = DetermineBiome();
            _backdrop.texture = UiFactory.LoadArt("Art/World/" + biome);
            _ambientParticles.SetBiome(biome);
            UpdateMusicMood();

            if (showTop && _session != null)
            {
                string loc = _activeScreen == RunScreen.Map
                    ? "Expedition Map"
                    : (_session.ActiveNode != null ? _session.ActiveNode.Label : _activeScreen.ToString());
                string turnBit = inCombat ? $" · Turn {_session.CurrentCombat.TurnNumber}" : "";
                _topTitle.text = $"{ExpeditionCatalog.OriginName(_session.Origin)}  ·  HP {_session.Player.Hp}/{_session.Player.MaxHp}  ·  <color=#ffe07a>{_session.Gold}g</color>  ·  {loc}{turnBit}";
                _relicsLabel.text = _session.Relics.Count > 0
                    ? "✦ " + string.Join(" · ", _session.Relics.Select(r => ExpeditionCatalog.RelicName(r)))
                    : "";
            }

            if (inCombat)
                RenderCombatView();
            else
                RenderAdventureScreen();

            RenderModals();
        }

        private string DetermineBiome()
        {
            if (_activeScreen == RunScreen.Title || _activeScreen == RunScreen.OriginSelect) return "observatory";
            if (_activeScreen == RunScreen.Victory) return "victory";
            if (_activeScreen == RunScreen.Defeat) return "defeat";
            if (_activeScreen == RunScreen.Map) return "sanctuary";
            if (_activeScreen == RunScreen.Forge) return "kiln";
            if (_activeScreen == RunScreen.Event && _session?.ActiveEvent != null) return _session.ActiveEvent.ArtKey;
            if (_session?.ActiveNode != null && !string.IsNullOrEmpty(_session.ActiveNode.BiomeKey)) return _session.ActiveNode.BiomeKey;
            return "kiln";
        }

        private void UpdateMusicMood()
        {
            if (ProceduralSfx.Instance == null) return;
            if (_activeScreen == RunScreen.Combat && _session?.ActiveNode?.Type == MapNodeType.Boss)
                ProceduralSfx.Instance.SetMusicMood(MusicMood.Boss);
            else if (_activeScreen == RunScreen.Combat)
                ProceduralSfx.Instance.SetMusicMood(MusicMood.Combat);
            else
                ProceduralSfx.Instance.SetMusicMood(MusicMood.Explore);
        }

        private void RenderAdventureScreen()
        {
            switch (_activeScreen)
            {
                case RunScreen.Title:
                    ExpeditionScreens.RenderTitle(
                        _adventureRoot,
                        hasActiveRun: _session != null && _session.Screen != RunScreen.Victory && _session.Screen != RunScreen.Defeat,
                        onNewExpedition: () => { _activeScreen = RunScreen.OriginSelect; ProceduralSfx.Instance?.PlaySocket(); RefreshAll(); },
                        onContinue: () => { if (_session != null) { _activeScreen = _session.Screen; RefreshAll(); } },
                        onCodex: () => { _showCodexModal = true; RefreshAll(); },
                        onQuit: () => Application.Quit());
                    break;

                case RunScreen.OriginSelect:
                    ExpeditionScreens.RenderOriginSelect(
                        _adventureRoot,
                        onPickOrigin: origin => { _seedCounter++; BeginExpedition(origin, _seedCounter); },
                        onBack: () => { _activeScreen = RunScreen.Title; RefreshAll(); });
                    break;

                case RunScreen.Map:
                    ExpeditionScreens.RenderBranchingMap(_adventureRoot, _session, nodeId =>
                    {
                        ProceduralSfx.Instance?.PlaySocket();
                        _session.EnterNode(nodeId);
                        _selectedWord = null;
                        _selectedGems.Clear();
                        _selectedEnemyIndex = 0;
                        _activeScreen = _session.Screen;
                        RefreshAll();
                    });
                    break;

                case RunScreen.Forge:
                    ExpeditionScreens.RenderForge(_adventureRoot, _session, msg =>
                    {
                        _fx.SpawnFloatingText(new Vector2(0f, 90f), msg, new Color(1f, 0.88f, 0.44f, 1f), 30);
                        _activeScreen = _session.Screen;
                        RefreshAll();
                    });
                    break;

                case RunScreen.Event:
                    ExpeditionScreens.RenderEvent(_adventureRoot, _session,
                        onChoice: idx => { _session.ResolveEventChoice(idx); RefreshAll(); },
                        onContinue: () => { _session.Screen = RunScreen.Map; _activeScreen = RunScreen.Map; RefreshAll(); });
                    break;

                case RunScreen.Merchant:
                    ExpeditionScreens.RenderMerchant(_adventureRoot, _session,
                        onBuy: offerId =>
                        {
                            if (_session.BuyShopOffer(offerId, out string msg))
                            {
                                ProceduralSfx.Instance?.PlayCoins();
                                _fx.SpawnFloatingText(new Vector2(0f, 120f), msg, new Color(1f, 0.88f, 0.36f, 1f), 28);
                            }
                            RefreshAll();
                        },
                        onLeave: () => { _session.Screen = RunScreen.Map; _activeScreen = RunScreen.Map; RefreshAll(); });
                    break;

                case RunScreen.Reward:
                    UiFactory.ClearChildren(_adventureRoot);
                    RenderRewardScreen(_adventureRoot);
                    break;

                case RunScreen.Victory:
                case RunScreen.Defeat:
                    UiFactory.ClearChildren(_adventureRoot);
                    RenderEndScreen(_adventureRoot);
                    break;
            }
        }

        private void RenderCombatView()
        {
            var eng = _session.CurrentCombat;
            if (_selectedWord != null && !eng.WordHand.Contains(_selectedWord)) _selectedWord = null;
            _selectedGems.RemoveAll(g => !eng.GemTray.Contains(g));
            if (_selectedEnemyIndex >= eng.Enemies.Count || !eng.Enemies[_selectedEnemyIndex].IsAlive)
            {
                _selectedEnemyIndex = eng.Enemies.FindIndex(e => e.IsAlive);
                if (_selectedEnemyIndex < 0) _selectedEnemyIndex = 0;
            }

            _deckPileLabel.text = $"<b>WORDS</b>\nDraw: {eng.WordDrawPile.Count}\nDisc: {eng.WordDiscardPile.Count}";
            _pouchPileLabel.text = $"<b>POUCH</b>\nLeft: {eng.GemPouch.Count}\nSpent: {eng.GemSpent.Count}";
            _endTurnBtn.interactable = !_isAnimating && eng.State == Outcome.InProgress;
            if (_rerollBtn != null)
            {
                bool canReroll = !_isAnimating && eng.State == Outcome.InProgress && eng.RerollsRemaining > 0 && eng.GemTray.Any(g => !g.IsLocked);
                _rerollBtn.interactable = canReroll;
                _rerollBtnLabel.text = eng.RerollsRemaining > 0 ? $"REROLL [R] ({eng.RerollsRemaining})" : "REROLLED";
            }
            if (_tooltipBox != null) _tooltipBox.SetActive(false);

            RenderPlayer(eng);
            RenderClashCenter(eng);
            RenderEnemies(eng);
            RenderCastRibbon(eng);
            RenderFannedHand(eng);
            RenderDiceTray(eng);

            if (eng.State != Outcome.InProgress && !_isAnimating)
            {
                _session.CompleteActiveCombat();
                _activeScreen = _session.Screen;
                RefreshAll();
            }
        }

        private void RenderPlayer(CombatEngine eng)
        {
            UiFactory.ClearChildren(_playerAnchor);
            var p = eng.Player;

            var shadow = new GameObject("Shadow", typeof(RectTransform), typeof(Image));
            shadow.transform.SetParent(_playerAnchor, false);
            var sRt = shadow.GetComponent<RectTransform>();
            sRt.anchorMin = new Vector2(0.18f, 0.21f); sRt.anchorMax = new Vector2(0.82f, 0.29f);
            sRt.offsetMin = Vector2.zero; sRt.offsetMax = Vector2.zero;
            var sImg = shadow.GetComponent<Image>();
            sImg.sprite = ProceduralArt.CircleSprite(64, softGlow: true);
            sImg.color = new Color(0f, 0f, 0f, 0.65f);
            sImg.raycastTarget = false;

            var artHolder = new GameObject("WizardFigure", typeof(RectTransform));
            artHolder.transform.SetParent(_playerAnchor, false);
            var aRt = artHolder.GetComponent<RectTransform>();
            aRt.anchorMin = new Vector2(0.06f, 0.23f); aRt.anchorMax = new Vector2(0.94f, 0.95f);
            aRt.offsetMin = Vector2.zero; aRt.offsetMax = Vector2.zero;
            var img = UiFactory.ArtImage(artHolder.transform, "Img", "Art/Figures/" + p.ArtKey);
            img.raycastTarget = false;

            _playerRig = artHolder.AddComponent<FigureRig>();
            _playerRig.BobAmplitude = 5.5f;
            _playerRig.BobSpeed = 2.0f;
            _playerRig.TargetImage = img;
            _playerVisualRt = aRt;

            var hpBar = UiFactory.CreateHpBar(_playerAnchor, "PlayerHP", p.Hp, p.MaxHp, p.Ward, new Color(0.78f, 0.20f, 0.22f, 1f));
            var hpRt = hpBar.GetComponent<RectTransform>();
            hpRt.anchorMin = new Vector2(0.10f, 0.13f); hpRt.anchorMax = new Vector2(0.90f, 0.21f);
            hpRt.offsetMin = Vector2.zero; hpRt.offsetMax = Vector2.zero;

            string reflectBit = p.ReflectPercent > 0 ? "<color=#7dd3fc>✦ 100% REFLECT</color>  " : "";
            var stTxt = UiFactory.Label(_playerAnchor, "Statuses", $"<b>{p.Name}</b>\n{reflectBit}{FormatStatusPills(p)}", 15, Color.white, TextAnchor.UpperCenter, true);
            stTxt.raycastTarget = false;
            stTxt.rectTransform.anchorMin = new Vector2(0.02f, 0.00f); stTxt.rectTransform.anchorMax = new Vector2(0.98f, 0.125f);
            stTxt.rectTransform.offsetMin = Vector2.zero; stTxt.rectTransform.offsetMax = Vector2.zero;
            var ol = stTxt.gameObject.AddComponent<Outline>();
            ol.effectColor = new Color(0f, 0f, 0f, 0.92f); ol.effectDistance = new Vector2(1.5f, -1.5f);
        }

        private void RenderClashCenter(CombatEngine eng)
        {
            UiFactory.ClearChildren(_clashCenterAnchor);

            // Alchemy Chain Medallion (only appears once you start chaining spells this turn!)
            if (eng.SpellsCastThisTurn > 0)
            {
                var chainPill = UiFactory.PanelBox(_clashCenterAnchor, "ChainMedallion",
                    new Color(0.18f, 0.11f, 0.04f, 0.92f), new Color(1f, 0.86f, 0.34f, 1f), 2f);
                var cRt = chainPill.GetComponent<RectTransform>();
                cRt.anchorMin = new Vector2(0.12f, 0.83f); cRt.anchorMax = new Vector2(0.88f, 0.96f);
                cRt.offsetMin = Vector2.zero; cRt.offsetMax = Vector2.zero;
                chainPill.GetComponent<Image>().raycastTarget = false;
                var cl = UiFactory.Label(chainPill.transform, "ChainTxt",
                    $"✦ ALCHEMY CHAIN x{eng.SpellsCastThisTurn + 1}  <color=#fde68a>(+{eng.SpellsCastThisTurn} PWR)</color>",
                    15, new Color(1f, 0.94f, 0.62f, 1f), TextAnchor.MiddleCenter, true);
                cl.raycastTarget = false;
                UiFactory.Stretch(cl.rectTransform, 6, 2);
            }

            // Live Pair Reaction / Surge / Shatter Clash Emblem floating cleanly in the open air between wizards!
            var preview = SpellRules.BuildPreview(eng, _selectedWord, _selectedGems, _selectedEnemyIndex);
            if (!preview.Valid) return;

            bool hasReaction = preview.Reaction != PairReaction.None;
            if (!hasReaction && !preview.WillSurge && !preview.WillShatterChill) return;

            Color c1 = UiFactory.ElementColor(preview.PrimaryElement);
            Color c2 = preview.SecondaryElement.HasValue ? UiFactory.ElementColor(preview.SecondaryElement.Value) : new Color(1f, 0.88f, 0.36f, 1f);

            var emblem = UiFactory.PanelBox(_clashCenterAnchor, "ClashEmblem",
                new Color(0.07f, 0.06f, 0.12f, 0.88f), hasReaction ? new Color(1f, 0.84f, 0.34f, 0.98f) : c1, 2.5f);
            var eRt = emblem.GetComponent<RectTransform>();
            eRt.anchorMin = new Vector2(0.00f, 0.32f); eRt.anchorMax = new Vector2(1.00f, 0.70f);
            eRt.offsetMin = Vector2.zero; eRt.offsetMax = Vector2.zero;
            emblem.GetComponent<Image>().raycastTarget = false;

            // Soft elemental orb aura behind reaction title
            var orb1 = new GameObject("Orb1", typeof(RectTransform), typeof(Image));
            orb1.transform.SetParent(emblem.transform, false);
            var o1Rt = orb1.GetComponent<RectTransform>();
            o1Rt.anchorMin = new Vector2(0.36f, 0.50f); o1Rt.anchorMax = new Vector2(0.36f, 0.50f);
            o1Rt.sizeDelta = new Vector2(110f, 110f);
            var o1Img = orb1.GetComponent<Image>();
            o1Img.sprite = ProceduralArt.CircleSprite(64, softGlow: true);
            o1Img.color = new Color(c1.r, c1.g, c1.b, 0.38f);
            o1Img.raycastTarget = false;

            if (preview.SecondaryElement.HasValue)
            {
                var orb2 = new GameObject("Orb2", typeof(RectTransform), typeof(Image));
                orb2.transform.SetParent(emblem.transform, false);
                var o2Rt = orb2.GetComponent<RectTransform>();
                o2Rt.anchorMin = new Vector2(0.64f, 0.50f); o2Rt.anchorMax = new Vector2(0.64f, 0.50f);
                o2Rt.sizeDelta = new Vector2(110f, 110f);
                var o2Img = orb2.GetComponent<Image>();
                o2Img.sprite = ProceduralArt.CircleSprite(64, softGlow: true);
                o2Img.color = new Color(c2.r, c2.g, c2.b, 0.38f);
                o2Img.raycastTarget = false;
            }

            string titleLine = hasReaction
                ? $"<color=#ffe07a><b>★ {CatalogInfo.ReactionName(preview.Reaction).ToUpper()}{(_selectedWord.Word == WordId.Nova ? " ×2!" : "")} ★</b></color>"
                : $"<color=#ffe07a><b>★ {preview.SpellTitle.ToUpper()} ★</b></color>";

            string detailLine = hasReaction
                ? $"<size=14>{CatalogInfo.ReactionSummary(preview.Reaction)}</size>"
                : "";

            var tags = new List<string>();
            if (preview.WillSurge) tags.Add("<color=#fde047><b>★ SURGE</b></color>");
            if (preview.WillShatterChill) tags.Add("<color=#67e8f9><b>★ SHATTER x1.5</b></color>");
            if (preview.IsLethal) tags.Add("<color=#ff6b6b><b>★ LETHAL</b></color>");
            string tagLine = tags.Count > 0 ? "\n<size=15>" + string.Join(" · ", tags) + "</size>" : "";

            var txt = UiFactory.Label(emblem.transform, "ClashTxt",
                $"{titleLine}\n{detailLine}{tagLine}",
                19, Color.white, TextAnchor.MiddleCenter, true);
            txt.raycastTarget = false;
            UiFactory.Stretch(txt.rectTransform, 12, 8);
            var ol = txt.gameObject.AddComponent<Outline>();
            ol.effectColor = new Color(0f, 0f, 0f, 0.94f); ol.effectDistance = new Vector2(1.5f, -1.5f);
        }

        private void RenderEnemies(CombatEngine eng)
        {
            UiFactory.ClearChildren(_enemiesAnchor);
            _enemyVisualRts.Clear();
            _enemyRigs.Clear();

            int count = eng.Enemies.Count;
            for (int i = 0; i < count; i++)
            {
                int idx = i;
                var e = eng.Enemies[i];
                bool selected = idx == _selectedEnemyIndex && e.IsAlive;

                var eRoot = new GameObject($"Enemy_{idx}", typeof(RectTransform), typeof(Image), typeof(Button));
                eRoot.transform.SetParent(_enemiesAnchor, false);
                var rt = eRoot.GetComponent<RectTransform>();
                if (count == 1)
                {
                    rt.anchorMin = new Vector2(0.14f, 0.00f); rt.anchorMax = new Vector2(0.94f, 1.00f);
                }
                else
                {
                    // Clean side-by-side Slay-the-Spire framing!
                    float xMin = idx == 0 ? 0.00f : 0.50f;
                    float xMax = idx == 0 ? 0.49f : 1.00f;
                    rt.anchorMin = new Vector2(xMin, 0.02f); rt.anchorMax = new Vector2(xMax, 0.98f);
                }
                rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
                eRoot.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.01f);

                var btn = eRoot.GetComponent<Button>();
                btn.interactable = e.IsAlive;
                btn.onClick.AddListener(() =>
                {
                    if (_isAnimating) return;
                    _selectedEnemyIndex = idx;
                    ProceduralSfx.Instance?.PlayHover();
                    RefreshAll();
                });

                // Twin Counter-Rotating Arcane Sigils behind Rival Wizard Elites & the Archmage Boss!
                if (e.IsAlive && e.IsEliteOrBoss)
                {
                    var outerSigil = new GameObject("BossSigilOuter", typeof(RectTransform), typeof(Image));
                    outerSigil.transform.SetParent(eRoot.transform, false);
                    var osRt = outerSigil.GetComponent<RectTransform>();
                    osRt.anchorMin = new Vector2(0.5f, 0.55f); osRt.anchorMax = new Vector2(0.5f, 0.55f);
                    osRt.sizeDelta = count == 1 ? new Vector2(390f, 390f) : new Vector2(290f, 290f);
                    var osImg = outerSigil.GetComponent<Image>();
                    osImg.sprite = ProceduralArt.ArcaneSigilSprite(256);
                    osImg.color = new Color(1f, 0.84f, 0.30f, 0.62f);
                    osImg.raycastTarget = false;
                    outerSigil.AddComponent<RotateSigil>().DegreesPerSecond = 18f;

                    var innerSigil = new GameObject("BossSigilInner", typeof(RectTransform), typeof(Image));
                    innerSigil.transform.SetParent(eRoot.transform, false);
                    var isRt = innerSigil.GetComponent<RectTransform>();
                    isRt.anchorMin = new Vector2(0.5f, 0.55f); isRt.anchorMax = new Vector2(0.5f, 0.55f);
                    isRt.sizeDelta = count == 1 ? new Vector2(280f, 280f) : new Vector2(210f, 210f);
                    var isImg = innerSigil.GetComponent<Image>();
                    isImg.sprite = ProceduralArt.ArcaneSigilSprite(256);
                    isImg.color = new Color(0.55f, 0.88f, 1f, 0.48f);
                    isImg.raycastTarget = false;
                    innerSigil.AddComponent<RotateSigil>().DegreesPerSecond = -28f;
                }

                if (selected)
                {
                    var ret = new GameObject("TargetRing", typeof(RectTransform), typeof(Image));
                    ret.transform.SetParent(eRoot.transform, false);
                    var rRt = ret.GetComponent<RectTransform>();
                    rRt.anchorMin = new Vector2(0.16f, 0.20f); rRt.anchorMax = new Vector2(0.84f, 0.31f);
                    rRt.offsetMin = Vector2.zero; rRt.offsetMax = Vector2.zero;
                    var rImg = ret.GetComponent<Image>();
                    rImg.sprite = ProceduralArt.RingSprite(96, 0.22f);
                    rImg.color = new Color(1f, 0.35f, 0.28f, 0.92f);
                    rImg.raycastTarget = false;
                }

                var figHolder = new GameObject("EnemyFig", typeof(RectTransform));
                figHolder.transform.SetParent(eRoot.transform, false);
                var fRt = figHolder.GetComponent<RectTransform>();
                fRt.anchorMin = new Vector2(0.08f, 0.23f); fRt.anchorMax = new Vector2(0.92f, 0.84f);
                fRt.offsetMin = Vector2.zero; fRt.offsetMax = Vector2.zero;
                var img = UiFactory.ArtImage(figHolder.transform, "Img", "Art/Figures/" + e.ArtKey);
                img.raycastTarget = false;
                if (!e.IsAlive) img.color = new Color(0.25f, 0.25f, 0.25f, 0.28f);

                var rig = figHolder.AddComponent<FigureRig>();
                rig.BobAmplitude = e.IsAlive ? 5f : 0f;
                rig.BobSpeed = 2.2f;
                rig.PhaseOffset = 1.4f + idx;
                rig.TargetImage = img;
                _enemyVisualRts.Add(fRt);
                _enemyRigs.Add(rig);

                // Floating Dual-Die Intent Crest (renders BOTH dice when Boss/Rival Wizard casts a Pair Reaction!)
                if (e.IsAlive && e.NextIntent != null)
                {
                    var intent = e.NextIntent;
                    bool dual = intent.SecondaryElement.HasValue;
                    var intentPill = UiFactory.PanelBox(eRoot.transform, "IntentPill",
                        new Color(0.08f, 0.07f, 0.13f, 0.96f),
                        intent.Surged ? new Color(1f, 0.86f, 0.32f, 1f) : UiFactory.ElementColor(intent.PrimaryElement), 2f);
                    var ipRt = intentPill.GetComponent<RectTransform>();
                    ipRt.anchorMin = new Vector2(0.03f, 0.855f); ipRt.anchorMax = new Vector2(0.97f, 0.985f);
                    ipRt.offsetMin = Vector2.zero; ipRt.offsetMax = Vector2.zero;

                    CreateMiniIntentDie(intentPill.transform, "IntentDie1", intent.PrimaryDieSides, intent.PrimaryRoll,
                        intent.PrimaryElement, intent.PrimaryRoll == intent.PrimaryDieSides, 22f);

                    if (dual)
                    {
                        CreateMiniIntentDie(intentPill.transform, "IntentDie2", intent.SecondaryDieSides, intent.SecondaryRoll,
                            intent.SecondaryElement.Value, intent.SecondaryRoll == intent.SecondaryDieSides, 56f);
                    }

                    var itxt = UiFactory.Label(intentPill.transform, "IntentTxt",
                        $"<b>{intent.Description}</b>",
                        count == 1 ? 15 : 13,
                        intent.Surged ? new Color(1f, 0.92f, 0.42f, 1f) : new Color(1f, 0.94f, 0.80f, 1f),
                        TextAnchor.MiddleLeft, true);
                    itxt.raycastTarget = false;
                    itxt.rectTransform.anchorMin = Vector2.zero; itxt.rectTransform.anchorMax = Vector2.one;
                    itxt.rectTransform.offsetMin = new Vector2(dual ? 78f : 44f, 0f);
                    itxt.rectTransform.offsetMax = new Vector2(-8f, 0f);
                }

                // Live LETHAL badge if currently forged spell kills this targeted enemy!
                if (selected && _selectedWord != null && _selectedGems.Count > 0)
                {
                    var lp = SpellRules.BuildPreview(eng, _selectedWord, _selectedGems, _selectedEnemyIndex);
                    if (lp.Valid && lp.IsLethal)
                    {
                        var lBadge = UiFactory.PanelBox(eRoot.transform, "LethalBadge", new Color(0.58f, 0.10f, 0.12f, 0.98f), new Color(1f, 0.86f, 0.34f, 1f), 2f);
                        var lRt = lBadge.GetComponent<RectTransform>();
                        lRt.anchorMin = new Vector2(0.22f, 0.23f); lRt.anchorMax = new Vector2(0.78f, 0.31f);
                        lRt.offsetMin = Vector2.zero; lRt.offsetMax = Vector2.zero;
                        lBadge.AddComponent<PulseGlow>();
                        var ll = UiFactory.Label(lBadge.transform, "LT", "★ LETHAL! ★", 15, new Color(1f, 0.94f, 0.50f, 1f), TextAnchor.MiddleCenter, true);
                        ll.raycastTarget = false; UiFactory.Stretch(ll.rectTransform);
                    }
                }

                var hpBar = UiFactory.CreateHpBar(eRoot.transform, "EnemyHP", e.Hp, e.MaxHp, e.Ward,
                    selected ? new Color(0.92f, 0.24f, 0.22f, 1f) : new Color(0.68f, 0.22f, 0.26f, 1f));
                var hpRt = hpBar.GetComponent<RectTransform>();
                hpRt.anchorMin = new Vector2(0.08f, 0.13f); hpRt.anchorMax = new Vector2(0.92f, 0.215f);
                hpRt.offsetMin = Vector2.zero; hpRt.offsetMax = Vector2.zero;

                string bossTag = e.IsEliteOrBoss ? "  <color=#ffe07a>✦</color>" : "";
                var nameSt = UiFactory.Label(eRoot.transform, "NameSt",
                    $"<b>{e.Name}</b>{bossTag}\n{FormatStatusPills(e)}", 15, Color.white, TextAnchor.UpperCenter, true);
                nameSt.raycastTarget = false;
                nameSt.rectTransform.anchorMin = new Vector2(0.02f, 0.00f); nameSt.rectTransform.anchorMax = new Vector2(0.98f, 0.125f);
                nameSt.rectTransform.offsetMin = Vector2.zero; nameSt.rectTransform.offsetMax = Vector2.zero;
                var ol = nameSt.gameObject.AddComponent<Outline>();
                ol.effectColor = new Color(0f, 0f, 0f, 0.92f); ol.effectDistance = new Vector2(1.5f, -1.5f);
            }
        }

        private static void CreateMiniIntentDie(Transform parent, string name, int sides, int roll, Element elem, bool surged, float xPos)
        {
            var dieIcon = new GameObject(name, typeof(RectTransform), typeof(RawImage));
            dieIcon.transform.SetParent(parent, false);
            var diRt = dieIcon.GetComponent<RectTransform>();
            diRt.anchorMin = new Vector2(0f, 0.5f); diRt.anchorMax = new Vector2(0f, 0.5f);
            diRt.sizeDelta = new Vector2(30f, 30f);
            diRt.anchoredPosition = new Vector2(xPos, 0f);
            var diRaw = dieIcon.GetComponent<RawImage>();
            diRaw.texture = ProceduralArt.PolyhedralDieTexture(sides, UiFactory.ElementColor(elem), surged);
            diRaw.raycastTarget = false;

            var diNum = UiFactory.Label(dieIcon.transform, "N", roll.ToString(), 14, Color.white, TextAnchor.MiddleCenter, true);
            diNum.raycastTarget = false; UiFactory.Stretch(diNum.rectTransform);
            var dOl = diNum.gameObject.AddComponent<Outline>();
            dOl.effectColor = new Color(0f, 0f, 0f, 0.95f); dOl.effectDistance = new Vector2(1.4f, -1.4f);
        }

        private void RenderCastRibbon(CombatEngine eng)
        {
            UiFactory.ClearChildren(_castRibbonContainer);
            var preview = SpellRules.BuildPreview(eng, _selectedWord, _selectedGems, _selectedEnemyIndex);

            if (!preview.Valid)
            {
                string hint = _isDraggingDie
                    ? "<color=#ffe07a><b>DROP DIE ON ANY CARD TO SOCKET IT!</b></color>"
                    : (_selectedWord != null
                        ? $"<color=#ffe07a><b>{_selectedWord.DisplayName}</b></color> — {preview.InvalidReason}"
                        : "Drag a Gemstone Die onto any Card (or click Card + Die)  ·  Drag a loaded Card UP to cast!");
                var whisper = UiFactory.Label(_castRibbonContainer, "Whisper", hint, 16, new Color(0.90f, 0.90f, 0.95f, 0.88f), TextAnchor.MiddleCenter, true);
                whisper.raycastTarget = false;
                UiFactory.Stretch(whisper.rectTransform, 8, 4);
                var ol = whisper.gameObject.AddComponent<Outline>();
                ol.effectColor = new Color(0f, 0f, 0f, 0.92f); ol.effectDistance = new Vector2(1.5f, -1.5f);
                return;
            }

            Color borderCol = preview.Reaction != PairReaction.None
                ? new Color(1f, 0.84f, 0.32f, 1f)
                : UiFactory.ElementColor(preview.PrimaryElement);
            var pill = UiFactory.PanelBox(_castRibbonContainer, "ActiveCastPill", new Color(0.09f, 0.07f, 0.13f, 0.96f), borderCol, 2.5f);
            UiFactory.Stretch(pill.GetComponent<RectTransform>(), 0, 2);

            string lethalTag = preview.IsLethal ? "   <color=#ff6b6b><b>★ LETHAL! ★</b></color>" : "";
            string reactBit = preview.Reaction != PairReaction.None
                ? $"   <color=#ffe08a>✦ {CatalogInfo.ReactionName(preview.Reaction)}{(_selectedWord.Word == WordId.Nova ? " (×2!)" : "")}</color>"
                : "";

            var txt = UiFactory.Label(pill.transform, "SpellReadout",
                $"<color=#ffe494><b>{preview.SpellTitle}</b></color>   ·   <b>{preview.ExactBadgeText}</b>{lethalTag}{reactBit}",
                17, Color.white, TextAnchor.MiddleLeft, true);
            txt.raycastTarget = false;
            txt.rectTransform.anchorMin = new Vector2(0.02f, 0f); txt.rectTransform.anchorMax = new Vector2(0.75f, 1f);
            txt.rectTransform.offsetMin = Vector2.zero; txt.rectTransform.offsetMax = Vector2.zero;

            var castBtn = UiFactory.ActionButton(pill.transform, "CastBtn", "CAST  [Space]",
                new Color(0.74f, 0.30f, 0.14f, 1f), new Color(1f, 0.84f, 0.36f, 1f), 19, TryCastSelected);
            var cbRt = castBtn.GetComponent<RectTransform>();
            cbRt.anchorMin = new Vector2(0.76f, 0.10f); cbRt.anchorMax = new Vector2(0.92f, 0.90f);
            cbRt.offsetMin = Vector2.zero; cbRt.offsetMax = Vector2.zero;
            castBtn.interactable = !_isAnimating;

            var clrBtn = UiFactory.ActionButton(pill.transform, "ClearBtn", "×",
                new Color(0.20f, 0.16f, 0.22f, 0.96f), new Color(0.55f, 0.50f, 0.60f, 0.9f), 22, ClearSelection);
            var clRt = clrBtn.GetComponent<RectTransform>();
            clRt.anchorMin = new Vector2(0.93f, 0.10f); clRt.anchorMax = new Vector2(0.988f, 0.90f);
            clRt.offsetMin = Vector2.zero; clRt.offsetMax = Vector2.zero;
        }

        private void RenderFannedHand(CombatEngine eng)
        {
            UiFactory.ClearChildren(_handFanContainer);
            int n = eng.WordHand.Count;
            if (n == 0) return;

            float cardW = 166f;
            float cardH = 236f;
            float spread = Mathf.Min(150f, 800f / Mathf.Max(1, n));
            float startX = -((n - 1) * spread * 0.5f);
            Transform selectedCardTransform = null;

            for (int i = 0; i < n; i++)
            {
                var word = eng.WordHand[i];
                bool isSel = _selectedWord == word;
                bool hasGems = isSel && _selectedGems.Count > 0;
                CastPreview livePreview = hasGems ? SpellRules.BuildPreview(eng, word, _selectedGems, _selectedEnemyIndex) : null;
                bool validReady = livePreview != null && livePreview.Valid;

                float norm = n > 1 ? ((float)i / (n - 1)) * 2f - 1f : 0f;
                float angle = -norm * 7.2f;
                float arcY = -(norm * norm) * 18f;
                Vector2 basePos = new Vector2(startX + i * spread, arcY - 8f);

                bool isNova = word.Word == WordId.Nova;
                Color frameCol = validReady
                    ? (livePreview.Reaction != PairReaction.None ? new Color(1f, 0.84f, 0.30f, 1f) : UiFactory.ElementColor(livePreview.PrimaryElement))
                    : (isSel ? new Color(1f, 0.85f, 0.35f, 1f)
                        : (_isDraggingDie ? new Color(0.95f, 0.80f, 0.42f, 0.95f)
                            : (isNova ? new Color(0.96f, 0.72f, 0.30f, 0.96f) : new Color(0.58f, 0.50f, 0.38f, 0.92f))));
                Color cardBg = validReady
                    ? UiFactory.ElementTintDark(livePreview.PrimaryElement)
                    : (isNova ? new Color(0.18f, 0.11f, 0.10f, 0.98f) : new Color(0.13f, 0.11f, 0.16f, 0.98f));

                var cardGo = UiFactory.PanelBox(_handFanContainer, "Card_" + word.InstanceId, cardBg, frameCol, isSel || validReady ? 3.5f : 2.5f);
                var rt = cardGo.GetComponent<RectTransform>();
                rt.anchorMin = new Vector2(0.5f, 0.5f); rt.anchorMax = new Vector2(0.5f, 0.5f);
                rt.sizeDelta = new Vector2(cardW, cardH);
                rt.anchoredPosition = basePos + (isSel ? new Vector2(0f, 24f) : Vector2.zero);
                rt.localRotation = isSel ? Quaternion.identity : Quaternion.Euler(0f, 0f, angle);
                rt.localScale = isSel ? Vector3.one * 1.08f : Vector3.one;

                string artKey = validReady ? livePreview.CardArtKey : DefaultCardArtForWord(word.Word);
                var artFrame = UiFactory.Panel(cardGo.transform, "ArtFrame", new Color(0.05f, 0.05f, 0.08f, 1f),
                    new Vector2(0.07f, 0.38f), new Vector2(0.93f, 0.80f), Vector2.zero, Vector2.zero, rounded: false);
                artFrame.GetComponent<Image>().raycastTarget = false;
                var art = UiFactory.ArtImage(artFrame.transform, "CardArt", "Art/Cards/" + artKey, preserveAspect: false);
                art.raycastTarget = false;
                UiFactory.Stretch(art.rectTransform, 1, 1);

                string displayTitle = validReady ? livePreview.SpellTitle : word.Word.ToString().ToUpper();
                var titleLbl = UiFactory.Label(cardGo.transform, "Title", $"<b>{displayTitle}</b>", validReady ? 12 : 15,
                    new Color(0.99f, 0.94f, 0.80f, 1f), TextAnchor.MiddleCenter, true);
                titleLbl.raycastTarget = false;
                titleLbl.rectTransform.anchorMin = new Vector2(0.05f, 0.81f); titleLbl.rectTransform.anchorMax = new Vector2(0.95f, 0.96f);
                titleLbl.rectTransform.offsetMin = Vector2.zero; titleLbl.rectTransform.offsetMax = Vector2.zero;

                if (word.Rune != RuneId.None)
                {
                    var seal = UiFactory.PanelBox(cardGo.transform, "RuneSeal", new Color(0.14f, 0.24f, 0.38f, 0.98f), new Color(0.58f, 0.86f, 1f, 1f), 1.5f);
                    var sRt = seal.GetComponent<RectTransform>();
                    sRt.anchorMin = new Vector2(0.14f, 0.72f); sRt.anchorMax = new Vector2(0.86f, 0.83f);
                    sRt.offsetMin = Vector2.zero; sRt.offsetMax = Vector2.zero;
                    seal.GetComponent<Image>().raycastTarget = false;
                    var sl = UiFactory.Label(seal.transform, "RuneTxt", $"✦ {word.Rune.ToString().ToUpper()}", 11, new Color(0.84f, 0.95f, 1f, 1f), TextAnchor.MiddleCenter, true);
                    sl.raycastTarget = false;
                    UiFactory.Stretch(sl.rectTransform, 2, 0);
                }

                // Sockets cleanly reflect word.MaxSockets (1 for Amplify/Transmute/Mirror, 2 gold for Nova, 3 for Empower!)
                int maxSockets = word.MaxSockets;
                float sockSpacing = maxSockets == 3 ? 40f : 50f;
                float sockStartX = -((maxSockets - 1) * sockSpacing * 0.5f);
                for (int s = 0; s < maxSockets; s++)
                {
                    if (isSel && s < _selectedGems.Count)
                    {
                        var g = _selectedGems[s];
                        bool gSurge = g.IsRolledSurge(word.Rune);
                        var sockDie = new GameObject("SockDie_" + s, typeof(RectTransform), typeof(RawImage));
                        sockDie.transform.SetParent(cardGo.transform, false);
                        var sdRt = sockDie.GetComponent<RectTransform>();
                        sdRt.anchorMin = new Vector2(0.5f, 0.25f); sdRt.anchorMax = new Vector2(0.5f, 0.25f);
                        sdRt.sizeDelta = new Vector2(40f, 40f);
                        sdRt.anchoredPosition = new Vector2(sockStartX + s * sockSpacing, 0f);
                        var sdRaw = sockDie.GetComponent<RawImage>();
                        sdRaw.texture = ProceduralArt.PolyhedralDieTexture(g.Sides, UiFactory.ElementColor(g.Element), gSurge || g.Enchant != DieEnchant.None);
                        sdRaw.raycastTarget = false;

                        var dLbl = UiFactory.Label(sockDie.transform, "DLbl", $"{g.DisplayedFace}{(gSurge ? "★" : "")}", 15, Color.white, TextAnchor.MiddleCenter, true);
                        dLbl.raycastTarget = false; UiFactory.Stretch(dLbl.rectTransform);
                        var dOl = dLbl.gameObject.AddComponent<Outline>();
                        dOl.effectColor = new Color(0f, 0f, 0f, 0.95f); dOl.effectDistance = new Vector2(1.4f, -1.4f);
                    }
                    else
                    {
                        var sock = new GameObject("Socket_" + s, typeof(RectTransform), typeof(Image));
                        sock.transform.SetParent(cardGo.transform, false);
                        var skRt = sock.GetComponent<RectTransform>();
                        skRt.anchorMin = new Vector2(0.5f, 0.25f); skRt.anchorMax = new Vector2(0.5f, 0.25f);
                        skRt.sizeDelta = new Vector2(36f, 36f);
                        skRt.anchoredPosition = new Vector2(sockStartX + s * sockSpacing, 0f);
                        var skImg = sock.GetComponent<Image>();
                        skImg.sprite = ProceduralArt.CircleSprite(64, softGlow: false);
                        skImg.color = new Color(0.06f, 0.06f, 0.09f, 0.88f);
                        skImg.raycastTarget = false;

                        var ring = new GameObject("SockRing", typeof(RectTransform), typeof(Image));
                        ring.transform.SetParent(sock.transform, false);
                        UiFactory.Stretch(ring.GetComponent<RectTransform>());
                        var rImg = ring.GetComponent<Image>();
                        rImg.sprite = ProceduralArt.RingSprite(64, 0.18f);
                        rImg.color = _isDraggingDie ? new Color(1f, 0.86f, 0.36f, 0.98f)
                            : (isNova ? new Color(1f, 0.78f, 0.30f, 0.88f) : new Color(0.65f, 0.60f, 0.52f, 0.65f));
                        rImg.raycastTarget = false;
                    }
                }

                string tag;
                if (validReady)
                {
                    if (livePreview.EstimatedDamage > 0)
                        tag = livePreview.IsLethal
                            ? $"<color=#ff7878><b>{livePreview.EstimatedDamage} DMG · LETHAL!</b></color>"
                            : $"<b>{livePreview.EstimatedDamage} DMG{(livePreview.WillSurge ? " ★" : "")}</b>";
                    else
                        tag = $"<b>{livePreview.ExactBadgeText}</b>";
                }
                else
                {
                    tag = ShortWordTag(word.Word);
                }
                var tagLbl = UiFactory.Label(cardGo.transform, "Tag", tag, 12, new Color(0.94f, 0.92f, 0.86f, 1f), TextAnchor.MiddleCenter, true);
                tagLbl.raycastTarget = false;
                tagLbl.rectTransform.anchorMin = new Vector2(0.04f, 0.03f); tagLbl.rectTransform.anchorMax = new Vector2(0.96f, 0.16f);
                tagLbl.rectTransform.offsetMin = Vector2.zero; tagLbl.rectTransform.offsetMax = Vector2.zero;

                var ci = cardGo.AddComponent<CardInteraction>();
                ci.Word = word; ci.IsSelected = isSel; ci.CanDragToCast = validReady && !_isAnimating;
                ci.BaseAngle = angle; ci.BaseAnchoredPos = basePos;
                ci.TooltipText = $"{word.DisplayName}: {CatalogInfo.WordDescription(word.Word)}" + (word.Rune != RuneId.None ? $"  |  {word.Rune}: {SpellRules.RuneHint(word.Rune)}" : "");
                ci.OnTooltipShow = ShowTooltip;
                ci.OnTooltipHide = HideTooltip;
                ci.OnClicked = w =>
                {
                    if (_isAnimating) return;
                    _selectedWord = (_selectedWord == w) ? null : w;
                    if (_selectedWord != null)
                    {
                        while (_selectedGems.Count > _selectedWord.MaxSockets)
                            _selectedGems.RemoveAt(_selectedGems.Count - 1);
                    }
                    ProceduralSfx.Instance?.PlaySocket();
                    RefreshAll();
                };
                ci.OnDieDropped = (w, droppedGem) =>
                {
                    if (_isAnimating) return;
                    if (_selectedWord != w) { _selectedWord = w; _selectedGems.Clear(); }
                    AttachGemToSelectedWord(droppedGem, _fx.CanvasPosOf(rt));
                };
                ci.OnDraggedToCast = w => { if (!_isAnimating && _selectedWord == w && _selectedGems.Count >= w.MinSockets) TryCastSelected(); };
                if (isSel) selectedCardTransform = cardGo.transform;
            }

            if (selectedCardTransform != null) selectedCardTransform.SetAsLastSibling();
        }

        private void RenderDiceTray(CombatEngine eng)
        {
            UiFactory.ClearChildren(_diceTrayContainer);
            var row = new GameObject("DiceRow", typeof(RectTransform), typeof(HorizontalLayoutGroup));
            row.transform.SetParent(_diceTrayContainer, false);
            UiFactory.Stretch(row.GetComponent<RectTransform>(), 6, 4);
            var h = row.GetComponent<HorizontalLayoutGroup>();
            h.spacing = 6f; h.childControlWidth = true; h.childControlHeight = true; h.childForceExpandWidth = true; h.childForceExpandHeight = true;

            RuneId activeRune = _selectedWord != null ? _selectedWord.Rune : RuneId.None;

            foreach (var g in eng.GemTray)
            {
                var gem = g;
                int selIdx = _selectedGems.IndexOf(gem);
                bool sel = selIdx >= 0;
                bool isSurged = gem.IsRolledSurge(activeRune);
                bool boosted = gem.TurnTempBonus > 0;
                Color elemCol = UiFactory.ElementColor(gem.Element);

                var slot = new GameObject("DieSlot_" + gem.InstanceId, typeof(RectTransform), typeof(Image));
                slot.transform.SetParent(row.transform, false);
                slot.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.01f);

                // Pulsing golden SURGE halo behind any max-rolled (or Amplified!) mana-gem die!
                if (isSurged && !sel)
                {
                    var halo = new GameObject("SurgeHalo", typeof(RectTransform), typeof(Image));
                    halo.transform.SetParent(slot.transform, false);
                    var hRt = halo.GetComponent<RectTransform>();
                    hRt.anchorMin = new Vector2(0.02f, 0.27f); hRt.anchorMax = new Vector2(0.98f, 0.83f);
                    hRt.offsetMin = Vector2.zero; hRt.offsetMax = Vector2.zero;
                    var hImg = halo.GetComponent<Image>();
                    hImg.sprite = ProceduralArt.CircleSprite(64, softGlow: true);
                    hImg.color = new Color(1f, 0.88f, 0.30f, 0.65f);
                    hImg.raycastTarget = false;
                    halo.AddComponent<PulseGlow>();
                }

                // Holder keeps AspectRatioFitter strictly inside the middle band of the slot!
                var dieHolder = new GameObject("DieHolder", typeof(RectTransform));
                dieHolder.transform.SetParent(slot.transform, false);
                var dhRt = dieHolder.GetComponent<RectTransform>();
                dhRt.anchorMin = new Vector2(0.06f, 0.29f); dhRt.anchorMax = new Vector2(0.94f, 0.80f);
                dhRt.offsetMin = Vector2.zero; dhRt.offsetMax = Vector2.zero;

                var dieImgGo = new GameObject("DieFace", typeof(RectTransform), typeof(RawImage));
                dieImgGo.transform.SetParent(dieHolder.transform, false);
                UiFactory.Stretch(dieImgGo.GetComponent<RectTransform>());
                var raw = dieImgGo.GetComponent<RawImage>();
                raw.texture = ProceduralArt.PolyhedralDieTexture(gem.Sides, elemCol, sel || isSurged || gem.IsLocked || gem.Enchant != DieEnchant.None);
                raw.color = sel ? new Color(1f, 1f, 1f, 0.45f) : (gem.IsEphemeral ? new Color(0.82f, 0.96f, 1f, 0.88f) : Color.white);
                raw.raycastTarget = false;
                var fitter = dieImgGo.AddComponent<AspectRatioFitter>();
                fitter.aspectMode = AspectRatioFitter.AspectMode.FitInParent; fitter.aspectRatio = 1f;

                string faceStr = gem.RolledValue > 0 ? $"{gem.DisplayedFace}{(isSurged ? "★" : "")}" : $"d{gem.Sides}";
                Color numCol = isSurged
                    ? new Color(1f, 0.96f, 0.52f, 1f)
                    : (boosted ? new Color(0.55f, 1f, 0.72f, 1f) : Color.white);
                var num = UiFactory.Label(dieImgGo.transform, "RolledFace", faceStr, 28, numCol, TextAnchor.MiddleCenter, true);
                num.raycastTarget = false;
                UiFactory.Stretch(num.rectTransform);
                var ol = num.gameObject.AddComponent<Outline>();
                ol.effectColor = new Color(0f, 0f, 0f, 0.96f); ol.effectDistance = new Vector2(2f, -2f);

                // Top status pill: SLOT 1/2/3, LOCKED, ★ SURGE, or ECHO!
                string topPillText = sel ? $"SLOT {selIdx + 1}"
                    : (gem.IsLocked ? "LOCKED"
                        : (isSurged ? "★ SURGE"
                            : (gem.IsEphemeral ? "ECHO" : null)));
                if (!string.IsNullOrEmpty(topPillText))
                {
                    Color pBg = sel ? new Color(0.22f, 0.15f, 0.04f, 0.98f)
                        : (gem.IsLocked ? new Color(0.10f, 0.22f, 0.34f, 0.98f)
                            : (gem.IsEphemeral ? new Color(0.10f, 0.24f, 0.28f, 0.98f) : new Color(0.32f, 0.22f, 0.04f, 0.98f)));
                    Color pBorder = gem.IsLocked || gem.IsEphemeral
                        ? new Color(0.55f, 0.90f, 1f, 1f)
                        : new Color(1f, 0.88f, 0.34f, 1f);
                    var badge = UiFactory.PanelBox(slot.transform, "TopBadge", pBg, pBorder, 1.5f);
                    var bRt = badge.GetComponent<RectTransform>();
                    bRt.anchorMin = new Vector2(0.04f, 0.82f); bRt.anchorMax = new Vector2(0.96f, 0.98f);
                    bRt.offsetMin = Vector2.zero; bRt.offsetMax = Vector2.zero;
                    badge.GetComponent<Image>().raycastTarget = false;
                    var bl = UiFactory.Label(badge.transform, "BT", topPillText, 11, pBorder, TextAnchor.MiddleCenter, true);
                    bl.raycastTarget = false;
                    UiFactory.Stretch(bl.rectTransform, 2, 0);
                }

                // Bottom Caption: Element + Die Size (+boost) + Balatro Enchantment Badge!
                string boostBit = boosted ? $" <color=#6ee7b7>+{gem.TurnTempBonus}</color>" : "";
                string enchLine = !string.IsNullOrEmpty(gem.EnchantBadge)
                    ? $"<color={EnchantHexColor(gem.Enchant)}><b>{gem.EnchantBadge}</b></color>"
                    : (gem.IsEphemeral ? "<color=#67e8f9><b>ECHO DIE</b></color>" : "<color=#94a3b8>Standard</color>");

                var cap = UiFactory.Label(slot.transform, "Cap",
                    $"<b>{gem.Element}</b> d{gem.Sides}{boostBit}\n<size=11>{enchLine}</size>",
                    12, new Color(0.93f, 0.95f, 0.99f, 1f), TextAnchor.UpperCenter, true);
                cap.raycastTarget = false;
                cap.rectTransform.anchorMin = new Vector2(0f, 0.00f); cap.rectTransform.anchorMax = new Vector2(1f, 0.28f);
                cap.rectTransform.offsetMin = Vector2.zero; cap.rectTransform.offsetMax = Vector2.zero;

                var drag = slot.AddComponent<DraggableDie>();
                drag.Gem = gem; drag.IsSurged = isSurged; drag.RootCanvas = _canvas;
                string bonusInfo = gem.GrowthBonus > 0 ? $" [Growth +{gem.GrowthBonus}]" : "";
                drag.TooltipText = $"{gem.SpecimenName} ({gem.Element} d{gem.Sides}, face {gem.DisplayedFace}{(isSurged ? " ★SURGE" : "")}){bonusInfo} — {CatalogInfo.EnchantDescription(gem.Enchant)} [Right-Click to Lock]";
                drag.OnTooltipShow = ShowTooltip;
                drag.OnTooltipHide = HideTooltip;
                drag.OnDragStarted = _ => { _isDraggingDie = true; RefreshAll(); };
                drag.OnDragEnded = _ => { _isDraggingDie = false; RefreshAll(); };
                drag.OnRightClicked = rightGem =>
                {
                    if (_isAnimating) return;
                    bool locked = eng.ToggleLockGem(rightGem);
                    ProceduralSfx.Instance?.PlaySocket();
                    _fx.SpawnFloatingText(_fx.CanvasPosOf(dhRt) + new Vector2(0f, 45f), locked ? "LOCKED" : "UNLOCKED", new Color(0.65f, 0.90f, 1f, 1f), 20, 40f, 0.65f);
                    RefreshAll();
                };
                drag.OnClicked = clickedGem =>
                {
                    if (_isAnimating) return;
                    if (_selectedWord == null && eng.WordHand.Count > 0) _selectedWord = eng.WordHand[0];
                    AttachGemToSelectedWord(clickedGem, _fx.CanvasPosOf(dhRt));
                };
            }
        }

        private void AttachGemToSelectedWord(GemDie gem, Vector2 sparkPos)
        {
            if (_selectedGems.Contains(gem))
            {
                _selectedGems.Remove(gem);
            }
            else
            {
                int cap = _selectedWord != null ? _selectedWord.MaxSockets : 2;
                if (_selectedGems.Count >= cap) _selectedGems.RemoveAt(0);
                _selectedGems.Add(gem);
                _fx.SpawnParticleBurst(sparkPos, UiFactory.ElementColor(gem.Element), 8, false, 180f, 0.32f);
            }
            ProceduralSfx.Instance?.PlaySocket();
            RefreshAll();
        }

        private void TryCastSelected()
        {
            if (_isAnimating || _session?.CurrentCombat == null || _session.CurrentCombat.State != Outcome.InProgress) return;
            var eng = _session.CurrentCombat;
            var preview = SpellRules.BuildPreview(eng, _selectedWord, _selectedGems, _selectedEnemyIndex);
            if (!preview.Valid) return;

            StartCoroutine(AnimatePlayerCastRoutine(_selectedWord, new List<GemDie>(_selectedGems), _selectedEnemyIndex));
        }

        private IEnumerator AnimatePlayerCastRoutine(WordCard word, List<GemDie> gems, int targetEnemyIdx)
        {
            _isAnimating = true;
            var eng = _session.CurrentCombat;

            var preEnemyHp = eng.Enemies.Select(e => e.Hp).ToList();
            int prePlayerWard = eng.Player.Ward;

            // Execute deterministic rule engine!
            var rec = eng.CastPlayerSpell(word, gems, targetEnemyIdx);
            _selectedWord = null;
            _selectedGems.Clear();
            RefreshAll();

            // 1. Snappy Wizard cast lunge!
            _playerRig?.PlayCastLunge(1f);
            Vector2 fromPos = _fx.CanvasPosOf(_playerVisualRt);
            if (rec.Surged)
            {
                ProceduralSfx.Instance?.PlaySurge();
                _fx.Shake(13f, 0.24f);
                _fx.SpawnParticleBurst(fromPos + new Vector2(60f, 30f), new Color(1f, 0.88f, 0.30f, 1f), 20, false, 360f, 0.45f);
                _fx.SpawnFloatingText(fromPos + new Vector2(40f, 95f), "★ SURGE CAST! ★", new Color(1f, 0.92f, 0.34f, 1f), 32, 65f, 0.95f);
            }
            if (rec.GlassCracked)
                _fx.SpawnGlassCrack(fromPos + new Vector2(0f, 40f));
            if (rec.ChainCount >= 2)
                _fx.SpawnChainCallout(rec.ChainCount);

            yield return new WaitForSecondsRealtime(0.10f);

            // 2. Bespoke multi-element spell VFX!
            Vector2 toPos = (targetEnemyIdx >= 0 && targetEnemyIdx < _enemyVisualRts.Count)
                ? _fx.CanvasPosOf(_enemyVisualRts[targetEnemyIdx])
                : new Vector2(480f, 80f);
            Color elemCol = UiFactory.ElementColor(rec.PrimaryElement);

            if (rec.Word == WordId.Amplify)
            {
                int boost = rec.Surged ? 3 : 2;
                _fx.SpawnAmplifyWave(new Vector2(460f, -350f), boost);
            }
            else if (rec.Word == WordId.Ward || rec.Word == WordId.Transmute || rec.Word == WordId.Mirror)
            {
                ProceduralSfx.Instance?.PlayCastElement(rec.PrimaryElement);
                _fx.SpawnImpactRing(fromPos, elemCol, 2.5f, 0.42f);
                _fx.SpawnParticleBurst(fromPos, elemCol, 16, false, 240f, 0.48f);
                string pop = rec.Word == WordId.Transmute ? "+2 WORDS & +1 REROLL!"
                    : (rec.Word == WordId.Mirror ? "CLONED BEST DIE!"
                        : (eng.Player.Ward > prePlayerWard ? $"+{eng.Player.Ward - prePlayerWard} WARD" : rec.SpellTitle));
                _fx.SpawnFloatingText(fromPos + new Vector2(0f, 65f), pop, new Color(0.62f, 0.92f, 1f, 1f), 28);
            }
            else
            {
                yield return _fx.CastElementalSpellFx(fromPos, toPos, rec.PrimaryElement, rec.SecondaryElement, rec.Reaction, rec.Surged);
                if (rec.Word == WordId.Nova)
                {
                    _fx.Shake(18f, 0.36f);
                    _fx.SpawnImpactRing(toPos, new Color(1f, 0.88f, 0.34f, 1f), 3.8f, 0.48f);
                }
                if (rec.ShatteredChill)
                    _fx.SpawnShatterBurst(toPos);

                for (int i = 0; i < eng.Enemies.Count; i++)
                {
                    int delta = preEnemyHp[i] - eng.Enemies[i].Hp;
                    if (delta > 0 && i < _enemyVisualRts.Count)
                    {
                        if (i < _enemyRigs.Count) _enemyRigs[i]?.PlayHitRecoil(1f);
                        Vector2 ep = _fx.CanvasPosOf(_enemyVisualRts[i]);
                        _fx.SpawnFloatingText(ep + new Vector2(0f, 45f), $"-{delta}",
                            rec.Surged || rec.ShatteredChill ? new Color(1f, 0.92f, 0.32f, 1f) : new Color(1f, 0.40f, 0.34f, 1f),
                            rec.Surged || rec.Word == WordId.Nova ? 46 : 36);
                        if (!eng.Enemies[i].IsAlive)
                            _fx.SpawnParticleBurst(ep, elemCol, 26, false, 420f, 0.7f);
                    }
                }
            }

            yield return new WaitForSecondsRealtime(0.20f);
            _isAnimating = false;
            RefreshAll();
        }

        private void OnEndTurn()
        {
            if (_isAnimating || _session?.CurrentCombat == null || _session.CurrentCombat.State != Outcome.InProgress) return;
            StartCoroutine(AnimateEnemyTurnRoutine());
        }

        private IEnumerator AnimateEnemyTurnRoutine()
        {
            _isAnimating = true;
            _selectedWord = null;
            _selectedGems.Clear();

            var eng = _session.CurrentCombat;
            int prePlayerHp = eng.Player.Hp;

            var receipts = eng.EndPlayerTurnWithReceipts();
            Vector2 playerPos = _fx.CanvasPosOf(_playerVisualRt);

            for (int r = 0; r < receipts.Count; r++)
            {
                var rec = receipts[r];
                Vector2 enemyPos = r < _enemyVisualRts.Count ? _fx.CanvasPosOf(_enemyVisualRts[r]) : new Vector2(480f, 80f);
                if (r < _enemyRigs.Count) _enemyRigs[r]?.PlayCastLunge(-1f);
                yield return new WaitForSecondsRealtime(0.12f);

                Color col = UiFactory.ElementColor(rec.PrimaryElement);
                if (rec.Word == WordId.Ward)
                {
                    ProceduralSfx.Instance?.PlayCastElement(rec.PrimaryElement);
                    _fx.SpawnImpactRing(enemyPos, col, 2.1f, 0.34f);
                    _fx.SpawnFloatingText(enemyPos + new Vector2(0f, 65f), $"+{rec.TotalPower} WARD", new Color(0.62f, 0.90f, 1f, 1f), 25);
                }
                else
                {
                    yield return _fx.CastElementalSpellFx(enemyPos, playerPos, rec.PrimaryElement, rec.SecondaryElement, rec.Reaction, rec.Surged);
                    _playerRig?.PlayHitRecoil(-1f);
                    _fx.Shake(10f, 0.20f);
                }
                yield return new WaitForSecondsRealtime(0.14f);
            }

            int totalDmgTaken = prePlayerHp - eng.Player.Hp;
            if (totalDmgTaken > 0)
                _fx.SpawnFloatingText(playerPos + new Vector2(0f, 55f), $"-{totalDmgTaken}", new Color(1f, 0.32f, 0.32f, 1f), 36);

            // Fresh Turn Start: play dice clatter & sparkle newly rolled Gemstone Dice in tray!
            if (eng.State == Outcome.InProgress)
            {
                ProceduralSfx.Instance?.PlayDiceClatter();
                _fx.SpawnParticleBurst(new Vector2(460f, -350f), new Color(0.85f, 0.92f, 1f, 0.9f), 14, false, 240f, 0.38f);
            }

            _isAnimating = false;
            RefreshAll();
        }

        private void OnRerollDice()
        {
            if (_isAnimating || _session?.CurrentCombat == null || _session.CurrentCombat.State != Outcome.InProgress) return;
            var eng = _session.CurrentCombat;
            if (!eng.RerollUnlockedTrayDice()) return;
            _selectedGems.RemoveAll(g => !g.IsLocked);
            ProceduralSfx.Instance?.PlayDiceClatter();
            _fx.SpawnParticleBurst(new Vector2(460f, -350f), new Color(0.95f, 0.80f, 1f, 1f), 18, false, 280f, 0.42f);
            _fx.SpawnFloatingText(new Vector2(460f, -240f), "DICE REROLLED!", new Color(0.92f, 0.80f, 1f, 1f), 26, 55f, 0.8f);
            RefreshAll();
        }

        private void ShowTooltip(string text)
        {
            if (_tooltipBox == null || _tooltipLabel == null) return;
            _tooltipLabel.text = text;
            _tooltipBox.SetActive(true);
        }

        private void HideTooltip()
        {
            if (_tooltipBox != null) _tooltipBox.SetActive(false);
        }

        private void ClearSelection()
        {
            _selectedWord = null;
            _selectedGems.Clear();
            RefreshAll();
        }

        private void RenderRewardScreen(Transform parent)
        {
            var win = UiFactory.PanelBox(parent, "RewardWin", new Color(0.09f, 0.08f, 0.13f, 0.96f), new Color(0.96f, 0.80f, 0.34f, 1f), 3f);
            var rt = win.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0.11f, 0.14f); rt.anchorMax = new Vector2(0.89f, 0.86f);
            rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;

            string relicBanner = _session.PendingBonusRelic.HasValue
                ? $"\n<size=17><color=#7ef2a6>✦ ELITE SPOILS: Claimed Relic [{ExpeditionCatalog.RelicName(_session.PendingBonusRelic.Value)}]!</color></size>"
                : "";
            var hdr = UiFactory.Label(win.transform, "Hdr",
                $"<b>VICTORY!</b>  —  Draft 1 Paired Grimoire Card + Enchanted Gemstone Die{relicBanner}",
                24, new Color(1f, 0.88f, 0.52f, 1f), TextAnchor.MiddleCenter, true);
            hdr.rectTransform.anchorMin = new Vector2(0.03f, 0.82f); hdr.rectTransform.anchorMax = new Vector2(0.97f, 0.96f);
            hdr.rectTransform.offsetMin = Vector2.zero; hdr.rectTransform.offsetMax = Vector2.zero;

            var row = new GameObject("RewardsRow", typeof(RectTransform), typeof(HorizontalLayoutGroup));
            row.transform.SetParent(win.transform, false);
            var rRt = row.GetComponent<RectTransform>();
            rRt.anchorMin = new Vector2(0.04f, 0.08f); rRt.anchorMax = new Vector2(0.96f, 0.78f);
            rRt.offsetMin = Vector2.zero; rRt.offsetMax = Vector2.zero;
            var h = row.GetComponent<HorizontalLayoutGroup>();
            h.spacing = 22f; h.childControlWidth = true; h.childControlHeight = true; h.childForceExpandWidth = true; h.childForceExpandHeight = true;

            for (int i = 0; i < _session.CurrentRewards.Count; i++)
            {
                int idx = i;
                var r = _session.CurrentRewards[i];
                var ec = UiFactory.ElementColor(r.Gem.Element);
                var cardBtn = UiFactory.ActionButton(row.transform, "Reward_" + idx, "", UiFactory.ElementTintDark(r.Gem.Element), ec, 18, () =>
                {
                    ProceduralSfx.Instance?.PlayLawSealed();
                    _session.PickRewardAndReturnToMap(idx);
                    _activeScreen = _session.Screen;
                    RefreshAll();
                });

                var art = UiFactory.ArtImage(cardBtn.transform, "RArt", "Art/Cards/" + CatalogInfo.CardArtFor(r.Word.Word, r.Gem.Element, PairReaction.None), preserveAspect: false);
                art.raycastTarget = false;
                art.rectTransform.anchorMin = new Vector2(0.08f, 0.48f); art.rectTransform.anchorMax = new Vector2(0.62f, 0.90f);
                art.rectTransform.offsetMin = Vector2.zero; art.rectTransform.offsetMax = Vector2.zero;

                var die = new GameObject("RDie", typeof(RectTransform), typeof(RawImage));
                die.transform.SetParent(cardBtn.transform, false);
                var dRt = die.GetComponent<RectTransform>();
                dRt.anchorMin = new Vector2(0.80f, 0.70f); dRt.anchorMax = new Vector2(0.80f, 0.70f);
                dRt.sizeDelta = new Vector2(94f, 94f);
                dRt.anchoredPosition = Vector2.zero;
                var dRaw = die.GetComponent<RawImage>();
                dRaw.texture = ProceduralArt.PolyhedralDieTexture(r.Gem.Sides, ec, true);
                dRaw.raycastTarget = false;
                var dl = UiFactory.Label(die.transform, "DL", $"d{r.Gem.Sides}", 24, Color.white, TextAnchor.MiddleCenter, true);
                dl.raycastTarget = false; UiFactory.Stretch(dl.rectTransform);
                var dOl = dl.gameObject.AddComponent<Outline>();
                dOl.effectColor = new Color(0f, 0f, 0f, 0.92f); dOl.effectDistance = new Vector2(1.8f, -1.8f);

                string enchBit = !string.IsNullOrEmpty(r.Gem.EnchantBadge)
                    ? $"\n<color={EnchantHexColor(r.Gem.Enchant)}>✦ {r.Gem.EnchantBadge}</color>"
                    : "";

                var lbl = UiFactory.Label(cardBtn.transform, "RLbl",
                    $"<b>{r.Title}</b>\n<color=#ffe08a>{r.Subtitle}</color>{enchBit}\n\n<size=14>{CatalogInfo.WordDescription(r.Word.Word)}</size>",
                    16, Color.white, TextAnchor.UpperCenter, false);
                lbl.raycastTarget = false;
                lbl.rectTransform.anchorMin = new Vector2(0.06f, 0.04f); lbl.rectTransform.anchorMax = new Vector2(0.94f, 0.45f);
                lbl.rectTransform.offsetMin = Vector2.zero; lbl.rectTransform.offsetMax = Vector2.zero;
            }
        }

        private void RenderEndScreen(Transform parent)
        {
            bool won = _activeScreen == RunScreen.Victory;
            var win = UiFactory.PanelBox(parent, "EndWin", new Color(0.09f, 0.08f, 0.13f, 0.96f),
                won ? new Color(1f, 0.84f, 0.34f, 1f) : new Color(0.90f, 0.32f, 0.32f, 1f), 3f);
            var rt = win.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0.22f, 0.18f); rt.anchorMax = new Vector2(0.78f, 0.82f);
            rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;

            string heading = won
                ? "<color=#ffe07a><b>ARCHMAGE CONQUERED — ALCHEMY TRIUMPH!</b></color>"
                : "<color=#ff8a80><b>FALLEN IN THE SHATTERED OBSERVATORY</b></color>";
            int enchantedCount = _session.MasterGemPouch.Count(g => g.Enchant != DieEnchant.None);
            int maxDie = _session.MasterGemPouch.Max(g => g.Sides);
            string runSummary =
                $"Origin: <b>{ExpeditionCatalog.OriginName(_session.Origin)}</b>   ·   Gold: <color=#ffe07a>{_session.Gold}g</color>\n\n" +
                $"Gemstone Pouch: <b>{_session.MasterGemPouch.Count} Dice</b> ({enchantedCount} Enchanted · Peak <b>d{maxDie}</b>)\n" +
                $"Grimoire Words: <b>{_session.MasterWordDeck.Count}</b>   ·   Relics Collected: <b>{_session.Relics.Count}</b>";

            var lbl = UiFactory.Label(win.transform, "EndTxt", heading + "\n\n" + runSummary, 22, Color.white, TextAnchor.MiddleCenter, false);
            lbl.rectTransform.anchorMin = new Vector2(0.06f, 0.30f); lbl.rectTransform.anchorMax = new Vector2(0.94f, 0.92f);
            lbl.rectTransform.offsetMin = Vector2.zero; lbl.rectTransform.offsetMax = Vector2.zero;

            var playBtn = UiFactory.ActionButton(win.transform, "AgainBtn", "New Expedition (Choose Origin)",
                new Color(0.20f, 0.44f, 0.26f, 1f), new Color(0.65f, 0.98f, 0.72f, 1f), 22, () =>
                {
                    _activeScreen = RunScreen.OriginSelect;
                    RefreshAll();
                });
            var pRt = playBtn.GetComponent<RectTransform>();
            pRt.anchorMin = new Vector2(0.18f, 0.08f); pRt.anchorMax = new Vector2(0.82f, 0.24f);
            pRt.offsetMin = Vector2.zero; pRt.offsetMax = Vector2.zero;
        }

        private void RenderModals()
        {
            UiFactory.ClearChildren(_modalRoot);
            if (_showCodexModal)
            {
                ExpeditionScreens.RenderCodexModal(_modalRoot, () => { _showCodexModal = false; RefreshAll(); });
                return;
            }
            if (_showHelpModal)
            {
                RenderHelpModal();
            }
        }

        private void RenderHelpModal()
        {
            var dim = UiFactory.Panel(_modalRoot, "Dim", new Color(0f, 0f, 0f, 0.78f), Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero, rounded: false);
            var win = UiFactory.PanelBox(dim.transform, "HelpWin", new Color(0.09f, 0.09f, 0.14f, 0.98f), new Color(0.60f, 0.78f, 0.98f, 1f), 3f);
            var rt = win.GetComponent<RectTransform>();
            rt.anchorMin = new Vector2(0.16f, 0.14f); rt.anchorMax = new Vector2(0.84f, 0.86f);
            rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;

            var lbl = UiFactory.Label(win.transform, "HelpTxt",
                "<b>MAGENESIS · DICE-FORGED ALCHEMY GUIDE</b>\n\n" +
                "<b>1. Roll-First Tabletop Tactics:</b> All 5 Gemstone Dice roll at turn start! <b>Drag a Die onto any Card</b> (or click Card + 1–2 Dice) to see exact damage & <b>LETHAL</b> previews. Drag a loaded Card UP or press <b>[Space]</b> to cast!\n\n" +
                "<b>2. Lock, Reroll & Amplify:</b> <b>Right-Click any Die</b> to <b>LOCK</b> its face across Rerolls <b>[R]</b> and Turns! Cast <b>Amplify</b> (+2 to all tray dice) to push dice over their max face into <b>★ SURGE (x1.5 power)</b>!\n\n" +
                "<b>3. 10 Pair Reactions & NOVA:</b> Socket 2 different Elements to ignite Pair Reactions (Fire+Frost = Thermal Shock, Fire+Verdure = Wildfire, etc.). Cast <b>NOVA</b> (2-die finisher) to trigger Pair Reactions <b>TWICE</b>!\n\n" +
                "<b>4. Forge & Enchant Dice:</b> Visit Arcane Forges to polish dice up to <b>d20</b> and bind Balatro-grade Enchantments: <b>GLASS (x2)</b>, <b>TWIN</b>, <b>GROWING</b>, <b>VOLATILE</b>, and <b>LOADED</b>! Press <b>[C]</b> anytime for the Alchemy Codex.",
                18, Color.white, TextAnchor.UpperLeft, false);
            lbl.rectTransform.anchorMin = new Vector2(0.05f, 0.17f); lbl.rectTransform.anchorMax = new Vector2(0.95f, 0.94f);
            lbl.rectTransform.offsetMin = Vector2.zero; lbl.rectTransform.offsetMax = Vector2.zero;

            var closeBtn = UiFactory.ActionButton(win.transform, "CloseHelp", "Back [F1]",
                new Color(0.18f, 0.28f, 0.44f, 1f), new Color(0.65f, 0.85f, 1f, 1f), 20, () => { _showHelpModal = false; RefreshAll(); });
            var cRt = closeBtn.GetComponent<RectTransform>();
            cRt.anchorMin = new Vector2(0.32f, 0.05f); cRt.anchorMax = new Vector2(0.68f, 0.14f);
            cRt.offsetMin = Vector2.zero; cRt.offsetMax = Vector2.zero;
        }

        private static string EnchantHexColor(DieEnchant e)
        {
            switch (e)
            {
                case DieEnchant.Glass: return "#7dd3fc";
                case DieEnchant.Volatile: return "#fbbf24";
                case DieEnchant.Growing: return "#4ade80";
                case DieEnchant.Twin: return "#d8b4fe";
                case DieEnchant.Loaded: return "#fcd34d";
                default: return "#cbd5e1";
            }
        }

        private static string ShortWordTag(WordId w)
        {
            switch (w)
            {
                case WordId.Strike: return "DMG + RIDER";
                case WordId.Ward: return "WARD + BOON";
                case WordId.Cleave: return "HIT ALL FOES";
                case WordId.Siphon: return "DMG + DRAIN";
                case WordId.Hex: return "STATUS + DRAW";
                case WordId.Catalyze: return "POP BURN & ROT";
                case WordId.Amplify: return "TRAY DICE +2!";
                case WordId.Transmute: return "+2 CARDS · REROLL";
                case WordId.Mirror: return "CLONE BEST DIE";
                case WordId.Nova: return "2 DICE · x1.5 & x2!";
                default: return w.ToString();
            }
        }

        private static string DefaultCardArtForWord(WordId w)
        {
            switch (w)
            {
                case WordId.Strike: return "arcane-bolt";
                case WordId.Ward: return "arcane-shield";
                case WordId.Cleave: return "fireball";
                case WordId.Siphon: return "cold-siphon";
                case WordId.Hex: return "blight";
                case WordId.Catalyze: return "ember-harvest";
                case WordId.Amplify: return "banked-embers";
                case WordId.Transmute: return "entropy-prism";
                case WordId.Mirror: return "crystal-ward";
                case WordId.Nova: return "firestorm-law";
                default: return "arcane-bolt";
            }
        }

        private static string FormatStatusPills(Combatant c)
        {
            var parts = new List<string>();
            if (c.Burn > 0) parts.Add($"<color=#ff7043>BURN {c.Burn}</color>");
            if (c.Chill > 0) parts.Add($"<color=#64b5f6>CHILL {c.Chill} [x1.5]</color>");
            if (c.Rot > 0) parts.Add($"<color=#ce93d8>ROT {c.Rot}</color>");
            return string.Join(" · ", parts);
        }
    }
}
