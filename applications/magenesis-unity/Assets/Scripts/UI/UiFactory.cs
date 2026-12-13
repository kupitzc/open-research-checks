using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Magenesis.Core;

namespace Magenesis.UI
{
    public static class UiFactory
    {
        private static Font _serif;
        private static Font _serifBold;
        private static readonly Dictionary<string, Texture2D> TexCache = new Dictionary<string, Texture2D>();

        public static Font Serif
        {
            get
            {
                if (_serif == null)
                    _serif = Resources.Load<Font>("Fonts/DejaVuSerif") ?? Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
                return _serif;
            }
        }

        public static Font SerifBold
        {
            get
            {
                if (_serifBold == null)
                    _serifBold = Resources.Load<Font>("Fonts/DejaVuSerif-Bold") ?? Serif;
                return _serifBold;
            }
        }

        public static Texture2D LoadArt(string resourcePath)
        {
            if (string.IsNullOrEmpty(resourcePath)) return null;
            if (TexCache.TryGetValue(resourcePath, out var cached)) return cached;
            var tex = Resources.Load<Texture2D>(resourcePath);
            TexCache[resourcePath] = tex;
            return tex;
        }

        public static Color ElementColor(Element e)
        {
            switch (e)
            {
                case Element.Fire: return new Color(0.90f, 0.30f, 0.18f, 1f);
                case Element.Frost: return new Color(0.24f, 0.68f, 0.94f, 1f);
                case Element.Verdure: return new Color(0.25f, 0.74f, 0.38f, 1f);
                case Element.Void: return new Color(0.62f, 0.32f, 0.82f, 1f);
                case Element.Radiance: return new Color(0.96f, 0.78f, 0.28f, 1f);
                default: return Color.gray;
            }
        }

        public static Color ElementTintDark(Element e)
        {
            var c = ElementColor(e);
            return new Color(c.r * 0.26f, c.g * 0.26f, c.b * 0.26f, 0.96f);
        }

        public static GameObject Panel(Transform parent, string name, Color bg, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax, bool rounded = true)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(Image));
            go.transform.SetParent(parent, false);
            var rt = go.GetComponent<RectTransform>();
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.offsetMin = offsetMin;
            rt.offsetMax = offsetMax;
            var img = go.GetComponent<Image>();
            img.color = bg;
            if (rounded)
            {
                img.sprite = ProceduralArt.RoundedRectSprite(64, 14);
                img.type = Image.Type.Sliced;
            }
            return go;
        }

        public static GameObject PanelBox(Transform parent, string name, Color bg, Color borderColor, float borderWidth = 2f)
        {
            // Outer border frame + inner rounded fill for crisp non-Excel tabletop corners!
            var outer = new GameObject(name, typeof(RectTransform), typeof(Image), typeof(Shadow));
            outer.transform.SetParent(parent, false);
            var outerImg = outer.GetComponent<Image>();
            outerImg.sprite = ProceduralArt.RoundedRectSprite(64, 14);
            outerImg.type = Image.Type.Sliced;
            outerImg.color = borderColor;

            var shadow = outer.GetComponent<Shadow>();
            shadow.effectColor = new Color(0f, 0f, 0f, 0.55f);
            shadow.effectDistance = new Vector2(0f, -5f);

            var inner = new GameObject("Fill", typeof(RectTransform), typeof(Image));
            inner.transform.SetParent(outer.transform, false);
            var innerImg = inner.GetComponent<Image>();
            innerImg.sprite = ProceduralArt.RoundedRectSprite(64, 12);
            innerImg.type = Image.Type.Sliced;
            innerImg.color = bg;
            innerImg.raycastTarget = false;
            Stretch(inner.GetComponent<RectTransform>(), borderWidth, borderWidth);

            return outer;
        }

        public static GameObject CreateHpBar(Transform parent, string name, int hp, int maxHp, int ward, Color fillColor)
        {
            var bar = PanelBox(parent, name, new Color(0.08f, 0.06f, 0.08f, 0.95f), new Color(0.32f, 0.28f, 0.36f, 0.9f), 2f);
            float ratio = maxHp > 0 ? Mathf.Clamp01((float)hp / maxHp) : 0f;

            var fill = new GameObject("HpFill", typeof(RectTransform), typeof(Image));
            fill.transform.SetParent(bar.transform, false);
            var fRt = fill.GetComponent<RectTransform>();
            fRt.anchorMin = new Vector2(0f, 0f);
            fRt.anchorMax = new Vector2(ratio, 1f);
            fRt.offsetMin = new Vector2(3f, 3f);
            fRt.offsetMax = new Vector2(-3f, -3f);
            var fImg = fill.GetComponent<Image>();
            fImg.sprite = ProceduralArt.RoundedRectSprite(32, 8);
            fImg.type = Image.Type.Sliced;
            fImg.color = fillColor;
            fImg.raycastTarget = false;

            string wardPart = ward > 0 ? $"   <color=#7dd3fc>[+{ward} W]</color>" : "";
            var lbl = Label(bar.transform, "HpTxt", $"<b>{hp} / {maxHp}</b>{wardPart}", 16, Color.white, TextAnchor.MiddleCenter, true);
            lbl.raycastTarget = false;
            Stretch(lbl.rectTransform, 4, 0);
            var ol = lbl.gameObject.AddComponent<Outline>();
            ol.effectColor = new Color(0f, 0f, 0f, 0.92f);
            ol.effectDistance = new Vector2(1.5f, -1.5f);
            return bar;
        }

        public static Text Label(Transform parent, string name, string text, int size, Color color, TextAnchor align = TextAnchor.MiddleLeft, bool bold = false)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(Text));
            go.transform.SetParent(parent, false);
            var t = go.GetComponent<Text>();
            t.font = bold ? SerifBold : Serif;
            t.fontSize = size;
            t.color = color;
            t.alignment = align;
            t.text = text;
            t.horizontalOverflow = HorizontalWrapMode.Wrap;
            t.verticalOverflow = VerticalWrapMode.Overflow;
            t.supportRichText = true;
            return t;
        }

        public static RawImage ArtImage(Transform parent, string name, string resourcePath, bool preserveAspect = true)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(RawImage));
            go.transform.SetParent(parent, false);
            var img = go.GetComponent<RawImage>();
            var tex = LoadArt(resourcePath);
            img.texture = tex;
            img.color = tex != null ? Color.white : new Color(0.2f, 0.2f, 0.24f, 0.5f);
            Stretch(img.rectTransform);
            if (preserveAspect && tex != null && tex.height > 0)
            {
                var fitter = go.AddComponent<AspectRatioFitter>();
                fitter.aspectMode = AspectRatioFitter.AspectMode.FitInParent;
                fitter.aspectRatio = (float)tex.width / tex.height;
            }
            return img;
        }

        public static Button ActionButton(Transform parent, string name, string caption, Color bg, Color border, int fontSize, System.Action onClick)
        {
            var go = PanelBox(parent, name, bg, border, 2.5f);
            var btn = go.AddComponent<Button>();
            var colors = btn.colors;
            colors.normalColor = Color.white;
            colors.highlightedColor = new Color(1.16f, 1.16f, 1.16f, 1f);
            colors.pressedColor = new Color(0.86f, 0.86f, 0.86f, 1f);
            colors.disabledColor = new Color(0.50f, 0.50f, 0.55f, 0.65f);
            btn.colors = colors;
            if (onClick != null) btn.onClick.AddListener(() => onClick());

            var lbl = Label(go.transform, "Label", caption, fontSize, new Color(0.98f, 0.96f, 0.90f, 1f), TextAnchor.MiddleCenter, true);
            lbl.raycastTarget = false;
            Stretch(lbl.rectTransform, 8, 4);
            return btn;
        }

        public static void Stretch(RectTransform rt, float padX = 0f, float padY = 0f)
        {
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = new Vector2(padX, padY);
            rt.offsetMax = new Vector2(-padX, -padY);
        }

        public static void ClearChildren(Transform parent)
        {
            for (int i = parent.childCount - 1; i >= 0; i--)
            {
                Object.Destroy(parent.GetChild(i).gameObject);
            }
        }
    }
}
