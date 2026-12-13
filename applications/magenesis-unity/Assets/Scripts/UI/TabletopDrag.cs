using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Magenesis.Core;

namespace Magenesis.UI
{
    /// <summary>
    /// Draggable Rolled Gemstone Die:
    /// Left-Click = quick-socket onto active card, Drag = drop onto any card,
    /// Right-Click = LOCK/UNLOCK rolled face across Rerolls & Turns, Hover = instant Cut tooltip.
    /// </summary>
    public class DraggableDie : MonoBehaviour, IBeginDragHandler, IDragHandler, IEndDragHandler, IPointerEnterHandler, IPointerExitHandler, IPointerClickHandler
    {
        public GemDie Gem;
        public bool IsSurged;
        public Canvas RootCanvas;
        public Action<GemDie> OnClicked;
        public Action<GemDie> OnRightClicked;
        public Action<GemDie> OnDragStarted;
        public Action<GemDie> OnDragEnded;
        public Action<string> OnTooltipShow;
        public Action OnTooltipHide;
        public string TooltipText;

        private GameObject _ghost;
        private RectTransform _ghostRt;
        private Vector3 _baseScale = Vector3.one;
        private bool _dragging;

        public void OnPointerEnter(PointerEventData eventData)
        {
            if (_dragging) return;
            ProceduralSfx.Instance?.PlayHover();
            transform.localScale = _baseScale * 1.10f;
            if (!string.IsNullOrEmpty(TooltipText)) OnTooltipShow?.Invoke(TooltipText);
        }

        public void OnPointerExit(PointerEventData eventData)
        {
            if (_dragging) return;
            transform.localScale = _baseScale;
            OnTooltipHide?.Invoke();
        }

        public void OnPointerClick(PointerEventData eventData)
        {
            if (_dragging) return;
            if (eventData.button == PointerEventData.InputButton.Right)
            {
                OnRightClicked?.Invoke(Gem);
                return;
            }
            OnClicked?.Invoke(Gem);
        }

        public void OnBeginDrag(PointerEventData eventData)
        {
            if (Gem == null || RootCanvas == null || eventData.button != PointerEventData.InputButton.Left) return;
            _dragging = true;
            OnTooltipHide?.Invoke();
            transform.localScale = _baseScale * 0.92f;
            ProceduralSfx.Instance?.PlayHover();

            _ghost = new GameObject("DragDieGhost", typeof(RectTransform), typeof(RawImage), typeof(CanvasGroup));
            _ghost.transform.SetParent(RootCanvas.transform, false);
            _ghostRt = _ghost.GetComponent<RectTransform>();
            _ghostRt.sizeDelta = new Vector2(96f, 96f);
            var raw = _ghost.GetComponent<RawImage>();
            raw.texture = ProceduralArt.PolyhedralDieTexture(Gem.Sides, UiFactory.ElementColor(Gem.Element), IsSurged || Gem.IsLocked);
            raw.raycastTarget = false;

            string faceTxt = Gem.RolledValue > 0 ? $"{Gem.DisplayedFace}{(IsSurged ? "★" : "")}" : $"d{Gem.Sides}";
            var lbl = UiFactory.Label(_ghost.transform, "Lbl", faceTxt, 32, Color.white, TextAnchor.MiddleCenter, true);
            lbl.raycastTarget = false;
            UiFactory.Stretch(lbl.rectTransform, 0, 0);
            var ol = lbl.gameObject.AddComponent<Outline>();
            ol.effectColor = new Color(0f, 0f, 0f, 0.95f);
            ol.effectDistance = new Vector2(2f, -2f);

            var cg = _ghost.GetComponent<CanvasGroup>();
            cg.blocksRaycasts = false;
            cg.alpha = 0.96f;

            UpdateGhostPos(eventData);
            OnDragStarted?.Invoke(Gem);
        }

        public void OnDrag(PointerEventData eventData)
        {
            if (_ghostRt != null) UpdateGhostPos(eventData);
        }

        public void OnEndDrag(PointerEventData eventData)
        {
            _dragging = false;
            transform.localScale = _baseScale;
            if (_ghost != null) Destroy(_ghost);
            _ghost = null;
            _ghostRt = null;
            OnDragEnded?.Invoke(Gem);
        }

        private void UpdateGhostPos(PointerEventData eventData)
        {
            var canvasRt = RootCanvas.transform as RectTransform;
            Vector2 local;
            if (RectTransformUtility.ScreenPointToLocalPointInRectangle(canvasRt, eventData.position, eventData.pressEventCamera, out local))
            {
                _ghostRt.anchoredPosition = local;
            }
        }
    }

    /// <summary>
    /// Fanned Grimoire Card interaction: smooth hover lift, hover tooltip, accepts dropped rolled Gemstone Dice,
    /// and supports dragging a loaded card upward onto the Arena to cast!
    /// </summary>
    public class CardInteraction : MonoBehaviour, IPointerEnterHandler, IPointerExitHandler, IPointerClickHandler, IDropHandler, IBeginDragHandler, IDragHandler, IEndDragHandler
    {
        public WordCard Word;
        public bool IsSelected;
        public bool CanDragToCast;
        public float BaseAngle;
        public Vector2 BaseAnchoredPos;
        public string TooltipText;
        public Action<WordCard> OnClicked;
        public Action<WordCard, GemDie> OnDieDropped;
        public Action<WordCard> OnDraggedToCast;
        public Action<string> OnTooltipShow;
        public Action OnTooltipHide;

        private RectTransform _rt;
        private int _origSibling;
        private bool _hovered;
        private bool _draggingCard;
        private Vector2 _dragStartMouse;

        private void Awake()
        {
            _rt = GetComponent<RectTransform>();
        }

        public void OnPointerEnter(PointerEventData eventData)
        {
            if (_draggingCard) return;
            _hovered = true;
            _origSibling = transform.GetSiblingIndex();
            transform.SetAsLastSibling();
            ProceduralSfx.Instance?.PlayHover();
            if (_rt != null)
            {
                _rt.anchoredPosition = BaseAnchoredPos + new Vector2(0f, 34f);
                _rt.localRotation = Quaternion.identity;
                _rt.localScale = Vector3.one * 1.12f;
            }
            if (!string.IsNullOrEmpty(TooltipText)) OnTooltipShow?.Invoke(TooltipText);
        }

        public void OnPointerExit(PointerEventData eventData)
        {
            if (_draggingCard) return;
            _hovered = false;
            OnTooltipHide?.Invoke();
            RestorePose();
        }

        public void OnPointerClick(PointerEventData eventData)
        {
            if (_draggingCard) return;
            OnClicked?.Invoke(Word);
        }

        public void OnDrop(PointerEventData eventData)
        {
            if (eventData.pointerDrag == null) return;
            var dragDie = eventData.pointerDrag.GetComponent<DraggableDie>();
            if (dragDie != null && dragDie.Gem != null)
            {
                OnDieDropped?.Invoke(Word, dragDie.Gem);
            }
        }

        public void OnBeginDrag(PointerEventData eventData)
        {
            if (!CanDragToCast) return;
            _draggingCard = true;
            OnTooltipHide?.Invoke();
            _dragStartMouse = eventData.position;
            transform.SetAsLastSibling();
        }

        public void OnDrag(PointerEventData eventData)
        {
            if (!_draggingCard || _rt == null) return;
            Vector2 delta = eventData.position - _dragStartMouse;
            _rt.anchoredPosition = BaseAnchoredPos + delta * 0.85f;
            _rt.localRotation = Quaternion.Euler(0f, 0f, Mathf.Clamp(-delta.x * 0.04f, -15f, 15f));
            _rt.localScale = Vector3.one * 1.14f;
        }

        public void OnEndDrag(PointerEventData eventData)
        {
            if (!_draggingCard) return;
            _draggingCard = false;
            Vector2 delta = eventData.position - _dragStartMouse;
            RestorePose();
            if (delta.y > 95f)
            {
                OnDraggedToCast?.Invoke(Word);
            }
        }

        private void RestorePose()
        {
            if (_rt == null) return;
            if (!_hovered)
            {
                transform.SetSiblingIndex(_origSibling);
                _rt.anchoredPosition = BaseAnchoredPos + (IsSelected ? new Vector2(0f, 24f) : Vector2.zero);
                _rt.localRotation = IsSelected ? Quaternion.identity : Quaternion.Euler(0f, 0f, BaseAngle);
                _rt.localScale = IsSelected ? Vector3.one * 1.08f : Vector3.one;
            }
        }
    }
}
