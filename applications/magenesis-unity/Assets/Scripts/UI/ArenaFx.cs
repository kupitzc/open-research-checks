using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Magenesis.Core;

namespace Magenesis.UI
{
    public class RotateSigil : MonoBehaviour
    {
        public float DegreesPerSecond = 18f;
        private void Update()
        {
            transform.Rotate(0f, 0f, DegreesPerSecond * Time.unscaledDeltaTime);
        }
    }

    public class PulseGlow : MonoBehaviour
    {
        public float Speed = 3.2f;
        public float MinScale = 0.94f;
        public float MaxScale = 1.09f;
        private void Update()
        {
            float s = Mathf.Lerp(MinScale, MaxScale, (Mathf.Sin(Time.unscaledTime * Speed) + 1f) * 0.5f);
            transform.localScale = Vector3.one * s;
        }
    }

    /// <summary>
    /// Brings character and Form art to life: organic breathing, subtle scale sway, cast lunges,
    /// hit recoil knockback, and bright damage hit-flashes so sprites never feel like static PNGs.
    /// </summary>
    public class FigureRig : MonoBehaviour
    {
        public float BobAmplitude = 5.5f;
        public float BobSpeed = 2.1f;
        public float PhaseOffset = 0f;
        public RawImage TargetImage;

        private RectTransform _rt;
        private Vector2 _basePos;
        private bool _captured;
        private Vector2 _animOffset;
        private Vector3 _animScale = Vector3.one;
        private float _animRotZ;

        private void LateUpdate()
        {
            if (_rt == null) _rt = GetComponent<RectTransform>();
            if (!_captured)
            {
                _basePos = _rt.anchoredPosition;
                _captured = true;
            }
            float t = Time.unscaledTime * BobSpeed + PhaseOffset;
            float bobY = Mathf.Sin(t) * BobAmplitude;
            float swayX = Mathf.Cos(t * 0.65f) * (BobAmplitude * 0.35f);
            float breath = 1f + Mathf.Sin(t) * 0.018f;

            _rt.anchoredPosition = _basePos + new Vector2(swayX, bobY) + _animOffset;
            _rt.localScale = new Vector3(_animScale.x * breath, _animScale.y * (2f - breath), 1f);
            _rt.localRotation = Quaternion.Euler(0f, 0f, _animRotZ);
        }

        public void PlayCastLunge(float dirX)
        {
            StopCoroutine(nameof(CastLungeRoutine));
            StartCoroutine(CastLungeRoutine(dirX));
        }

        private IEnumerator CastLungeRoutine(float dirX)
        {
            // Anticipation lean back
            float t = 0f;
            while (t < 0.12f)
            {
                t += Time.unscaledDeltaTime;
                float u = t / 0.12f;
                _animOffset = new Vector2(-dirX * 16f * u, 6f * u);
                _animRotZ = dirX * 5f * u;
                _animScale = Vector3.Lerp(Vector3.one, new Vector3(0.95f, 1.06f, 1f), u);
                yield return null;
            }
            // Snap forward!
            t = 0f;
            while (t < 0.10f)
            {
                t += Time.unscaledDeltaTime;
                float u = t / 0.10f;
                _animOffset = Vector2.Lerp(new Vector2(-dirX * 16f, 6f), new Vector2(dirX * 42f, 2f), u);
                _animRotZ = Mathf.Lerp(dirX * 5f, -dirX * 7f, u);
                _animScale = Vector3.Lerp(new Vector3(0.95f, 1.06f, 1f), new Vector3(1.10f, 0.94f, 1f), u);
                yield return null;
            }
            // Smooth settle
            t = 0f;
            while (t < 0.22f)
            {
                t += Time.unscaledDeltaTime;
                float u = t / 0.22f;
                _animOffset = Vector2.Lerp(new Vector2(dirX * 42f, 2f), Vector2.zero, u);
                _animRotZ = Mathf.Lerp(-dirX * 7f, 0f, u);
                _animScale = Vector3.Lerp(new Vector3(1.10f, 0.94f, 1f), Vector3.one, u);
                yield return null;
            }
            _animOffset = Vector2.zero;
            _animRotZ = 0f;
            _animScale = Vector3.one;
        }

        public void PlayHitRecoil(float knockDirX)
        {
            StopCoroutine(nameof(HitRecoilRoutine));
            StartCoroutine(HitRecoilRoutine(knockDirX));
        }

        private IEnumerator HitRecoilRoutine(float knockDirX)
        {
            Color orig = TargetImage != null ? TargetImage.color : Color.white;
            if (TargetImage != null) TargetImage.color = new Color(1f, 0.45f, 0.40f, 1f);

            float t = 0f;
            while (t < 0.26f)
            {
                t += Time.unscaledDeltaTime;
                float u = t / 0.26f;
                float damp = 1f - u;
                float jitter = Mathf.Sin(u * 45f) * 8f * damp;
                _animOffset = new Vector2(knockDirX * 28f * damp + jitter, 6f * damp);
                _animRotZ = -knockDirX * 9f * damp;
                _animScale = Vector3.Lerp(new Vector3(0.88f, 1.12f, 1f), Vector3.one, u);
                if (TargetImage != null && u > 0.35f)
                    TargetImage.color = Color.Lerp(new Color(1f, 0.55f, 0.50f, 1f), orig, (u - 0.35f) / 0.65f);
                yield return null;
            }
            _animOffset = Vector2.zero;
            _animRotZ = 0f;
            _animScale = Vector3.one;
            if (TargetImage != null) TargetImage.color = orig;
        }
    }

    /// <summary>
    /// Continuous atmospheric biome particle layer (kiln embers, cavern frost crystals,
    /// ruins bioluminescent spores, crypt violet wisps, observatory starlight).
    /// </summary>
    public class AmbientParticleField : MonoBehaviour
    {
        private class Mote
        {
            public RectTransform Rt;
            public Image Img;
            public Vector2 Pos;
            public Vector2 Vel;
            public float Phase;
            public float BaseAlpha;
            public float RotSpeed;
        }

        private readonly List<Mote> _motes = new List<Mote>();
        private string _activeBiome = "";
        private RectTransform _root;

        public void SetBiome(string biomeKey)
        {
            if (string.IsNullOrEmpty(biomeKey)) biomeKey = "observatory";
            if (_activeBiome == biomeKey && _motes.Count > 0) return;
            _activeBiome = biomeKey;

            if (_root == null) _root = GetComponent<RectTransform>();
            UiFactory.ClearChildren(transform);
            _motes.Clear();

            Color colA, colB;
            Sprite sp;
            float vyMin, vyMax, vxRange;

            switch (biomeKey)
            {
                case "kiln":
                    colA = new Color(1f, 0.52f, 0.16f, 0.85f);
                    colB = new Color(1f, 0.84f, 0.32f, 0.80f);
                    sp = ProceduralArt.SparkStarSprite(64);
                    vyMin = 28f; vyMax = 72f; vxRange = 22f;
                    break;
                case "cavern":
                    colA = new Color(0.55f, 0.88f, 1f, 0.78f);
                    colB = new Color(0.85f, 0.96f, 1f, 0.72f);
                    sp = ProceduralArt.DiamondShardSprite(48);
                    vyMin = -36f; vyMax = -14f; vxRange = 28f;
                    break;
                case "ruins":
                    colA = new Color(0.38f, 0.95f, 0.52f, 0.78f);
                    colB = new Color(0.82f, 1f, 0.45f, 0.70f);
                    sp = ProceduralArt.CircleSprite(64, softGlow: true);
                    vyMin = 10f; vyMax = 34f; vxRange = 24f;
                    break;
                case "crypt":
                    colA = new Color(0.72f, 0.42f, 1f, 0.78f);
                    colB = new Color(0.42f, 0.82f, 0.95f, 0.65f);
                    sp = ProceduralArt.CircleSprite(64, softGlow: true);
                    vyMin = 16f; vyMax = 44f; vxRange = 18f;
                    break;
                default: // observatory / title
                    colA = new Color(1f, 0.88f, 0.46f, 0.80f);
                    colB = new Color(0.75f, 0.62f, 1f, 0.75f);
                    sp = ProceduralArt.SparkStarSprite(64);
                    vyMin = 8f; vyMax = 24f; vxRange = 16f;
                    break;
            }

            for (int i = 0; i < 28; i++)
            {
                var go = new GameObject("Mote_" + i, typeof(RectTransform), typeof(Image));
                go.transform.SetParent(transform, false);
                var rt = go.GetComponent<RectTransform>();
                float sz = UnityEngine.Random.Range(10f, 26f);
                rt.sizeDelta = new Vector2(sz, sz);
                var pos = new Vector2(UnityEngine.Random.Range(-940f, 940f), UnityEngine.Random.Range(-500f, 500f));
                rt.anchoredPosition = pos;

                var img = go.GetComponent<Image>();
                img.sprite = sp;
                img.color = Color.Lerp(colA, colB, UnityEngine.Random.value);
                img.raycastTarget = false;

                _motes.Add(new Mote
                {
                    Rt = rt,
                    Img = img,
                    Pos = pos,
                    Vel = new Vector2(UnityEngine.Random.Range(-vxRange, vxRange), UnityEngine.Random.Range(vyMin, vyMax)),
                    Phase = UnityEngine.Random.Range(0f, 6.28f),
                    BaseAlpha = img.color.a,
                    RotSpeed = UnityEngine.Random.Range(-55f, 55f)
                });
            }
        }

        private void Update()
        {
            float dt = Time.unscaledDeltaTime;
            float t = Time.unscaledTime;
            for (int i = 0; i < _motes.Count; i++)
            {
                var m = _motes[i];
                if (m.Rt == null) continue;
                m.Pos += m.Vel * dt;
                m.Pos.x += Mathf.Sin(t * 1.4f + m.Phase) * 14f * dt;

                if (m.Pos.y > 540f) m.Pos.y = -540f;
                if (m.Pos.y < -540f) m.Pos.y = 540f;
                if (m.Pos.x > 970f) m.Pos.x = -970f;
                if (m.Pos.x < -970f) m.Pos.x = 970f;

                m.Rt.anchoredPosition = m.Pos;
                m.Rt.Rotate(0f, 0f, m.RotSpeed * dt);
                var c = m.Img.color;
                c.a = m.BaseAlpha * (0.45f + 0.55f * Mathf.Sin(t * 2.2f + m.Phase));
                m.Img.color = c;
            }
        }
    }

    public class ArenaFx : MonoBehaviour
    {
        private RectTransform _fxRoot;
        private RectTransform _shakeTarget;
        private Vector2 _shakeOrigPos;

        public void Init(RectTransform fxRoot, RectTransform shakeTarget)
        {
            _fxRoot = fxRoot;
            _shakeTarget = shakeTarget;
            _shakeOrigPos = shakeTarget != null ? shakeTarget.anchoredPosition : Vector2.zero;
        }

        public Vector2 CanvasPosOf(RectTransform target)
        {
            if (target == null || _fxRoot == null) return Vector2.zero;
            Vector3 world = target.TransformPoint(target.rect.center);
            Vector2 local;
            RectTransformUtility.ScreenPointToLocalPointInRectangle(_fxRoot, world, null, out local);
            return local;
        }

        public void Shake(float intensity = 10f, float duration = 0.22f)
        {
            if (_shakeTarget == null) return;
            StopCoroutine(nameof(ShakeRoutine));
            StartCoroutine(ShakeRoutine(intensity, duration));
        }

        private IEnumerator ShakeRoutine(float intensity, float duration)
        {
            float elapsed = 0f;
            while (elapsed < duration)
            {
                elapsed += Time.unscaledDeltaTime;
                float damper = 1f - (elapsed / duration);
                float dx = UnityEngine.Random.Range(-1f, 1f) * intensity * damper;
                float dy = UnityEngine.Random.Range(-1f, 1f) * intensity * damper;
                _shakeTarget.anchoredPosition = _shakeOrigPos + new Vector2(dx, dy);
                yield return null;
            }
            _shakeTarget.anchoredPosition = _shakeOrigPos;
        }

        public void SpawnFloatingText(Vector2 localPos, string text, Color color, int fontSize = 32, float rise = 90f, float dur = 1.1f)
        {
            if (_fxRoot == null) return;
            StartCoroutine(FloatingTextRoutine(localPos, text, color, fontSize, rise, dur));
        }

        private IEnumerator FloatingTextRoutine(Vector2 startPos, string text, Color color, int fontSize, float rise, float dur)
        {
            var go = new GameObject("FloatText", typeof(RectTransform), typeof(Text), typeof(Outline), typeof(Shadow));
            go.transform.SetParent(_fxRoot, false);
            var rt = go.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(680f, 90f);
            rt.anchoredPosition = startPos;

            var t = go.GetComponent<Text>();
            t.font = UiFactory.SerifBold;
            t.fontSize = fontSize;
            t.alignment = TextAnchor.MiddleCenter;
            t.color = color;
            t.text = text;
            t.raycastTarget = false;
            t.horizontalOverflow = HorizontalWrapMode.Overflow;

            var outline = go.GetComponent<Outline>();
            outline.effectColor = new Color(0f, 0f, 0f, 0.94f);
            outline.effectDistance = new Vector2(2.2f, -2.2f);
            var shadow = go.GetComponent<Shadow>();
            shadow.effectColor = new Color(0f, 0f, 0f, 0.75f);
            shadow.effectDistance = new Vector2(3f, -5f);

            float elapsed = 0f;
            while (elapsed < dur)
            {
                elapsed += Time.unscaledDeltaTime;
                float u = Mathf.Clamp01(elapsed / dur);
                float scale = u < 0.16f ? Mathf.Lerp(0.40f, 1.28f, u / 0.16f) : Mathf.Lerp(1.28f, 1.0f, (u - 0.16f) / 0.24f);
                rt.localScale = Vector3.one * scale;
                rt.anchoredPosition = startPos + new Vector2(0f, rise * (1f - Mathf.Pow(1f - u, 2.2f)));
                Color c = color;
                c.a = u < 0.65f ? 1f : Mathf.Lerp(1f, 0f, (u - 0.65f) / 0.35f);
                t.color = c;
                yield return null;
            }
            Destroy(go);
        }

        public void SpawnImpactRing(Vector2 localPos, Color color, float maxScale = 2.6f, float dur = 0.38f, bool implode = false)
        {
            if (_fxRoot == null) return;
            StartCoroutine(RingRoutine(localPos, color, maxScale, dur, implode));
        }

        private IEnumerator RingRoutine(Vector2 pos, Color color, float maxScale, float dur, bool implode)
        {
            var go = new GameObject("RingFX", typeof(RectTransform), typeof(Image));
            go.transform.SetParent(_fxRoot, false);
            var rt = go.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(120f, 120f);
            rt.anchoredPosition = pos;
            var img = go.GetComponent<Image>();
            img.sprite = ProceduralArt.RingSprite(96, 0.16f);
            img.color = color;
            img.raycastTarget = false;

            float elapsed = 0f;
            while (elapsed < dur)
            {
                elapsed += Time.unscaledDeltaTime;
                float u = Mathf.Clamp01(elapsed / dur);
                float s = implode
                    ? Mathf.Lerp(maxScale, 0.25f, u * u)
                    : Mathf.Lerp(0.35f, maxScale, 1f - Mathf.Pow(1f - u, 2.5f));
                rt.localScale = Vector3.one * s;
                Color c = color;
                c.a = implode ? Mathf.Sin(u * Mathf.PI) : Mathf.Lerp(0.95f, 0f, u);
                img.color = c;
                yield return null;
            }
            Destroy(go);
        }

        public void SpawnParticleBurst(Vector2 pos, Color color, int count = 16, bool diamonds = false, float speed = 340f, float dur = 0.55f, bool steamCloud = false)
        {
            if (_fxRoot == null) return;
            StartCoroutine(ParticleBurstRoutine(pos, color, count, diamonds, speed, dur, steamCloud));
        }

        private IEnumerator ParticleBurstRoutine(Vector2 origin, Color color, int count, bool diamonds, float speed, float dur, bool steamCloud)
        {
            Sprite sp = steamCloud
                ? ProceduralArt.CircleSprite(64, softGlow: true)
                : (diamonds ? ProceduralArt.DiamondShardSprite(48) : ProceduralArt.SparkStarSprite(64));

            var rts = new List<RectTransform>(count);
            var imgs = new List<Image>(count);
            var vels = new List<Vector2>(count);
            var rots = new List<float>(count);
            var sizes = new List<float>(count);

            for (int i = 0; i < count; i++)
            {
                var go = new GameObject("P_" + i, typeof(RectTransform), typeof(Image));
                go.transform.SetParent(_fxRoot, false);
                var rt = go.GetComponent<RectTransform>();
                float sz = steamCloud ? UnityEngine.Random.Range(48f, 92f) : UnityEngine.Random.Range(14f, 34f);
                rt.sizeDelta = new Vector2(sz, sz);
                rt.anchoredPosition = origin + UnityEngine.Random.insideUnitCircle * 18f;

                var img = go.GetComponent<Image>();
                img.sprite = sp;
                img.color = Color.Lerp(color, Color.white, UnityEngine.Random.Range(0.05f, 0.45f));
                img.raycastTarget = false;

                float ang = (i / (float)count) * Mathf.PI * 2f + UnityEngine.Random.Range(-0.35f, 0.35f);
                float spd = speed * UnityEngine.Random.Range(0.45f, 1.25f);
                rts.Add(rt);
                imgs.Add(img);
                vels.Add(new Vector2(Mathf.Cos(ang) * spd, Mathf.Sin(ang) * spd + (steamCloud ? 85f : 40f)));
                rots.Add(UnityEngine.Random.Range(-360f, 360f));
                sizes.Add(sz);
            }

            float elapsed = 0f;
            while (elapsed < dur)
            {
                float dt = Time.unscaledDeltaTime;
                elapsed += dt;
                float u = Mathf.Clamp01(elapsed / dur);
                for (int i = 0; i < rts.Count; i++)
                {
                    if (rts[i] == null) continue;
                    vels[i] *= (1f - dt * 2.4f);
                    if (!steamCloud) vels[i] += new Vector2(0f, -240f * dt);
                    rts[i].anchoredPosition += vels[i] * dt;
                    rts[i].Rotate(0f, 0f, rots[i] * dt);
                    float scale = steamCloud ? Mathf.Lerp(0.6f, 1.9f, u) : Mathf.Lerp(1.1f, 0.15f, u);
                    rts[i].localScale = Vector3.one * scale;
                    var c = imgs[i].color;
                    c.a = Mathf.Lerp(steamCloud ? 0.65f : 0.98f, 0f, u * u);
                    imgs[i].color = c;
                }
                yield return null;
            }
            for (int i = 0; i < rts.Count; i++) if (rts[i] != null) Destroy(rts[i].gameObject);
        }

        public void SpawnLightPillar(Vector2 targetPos, Color color)
        {
            if (_fxRoot == null) return;
            StartCoroutine(LightPillarRoutine(targetPos, color));
        }

        private IEnumerator LightPillarRoutine(Vector2 targetPos, Color color)
        {
            var go = new GameObject("LightPillar", typeof(RectTransform), typeof(Image));
            go.transform.SetParent(_fxRoot, false);
            var rt = go.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(130f, 920f);
            rt.anchoredPosition = targetPos + new Vector2(0f, 220f);
            var img = go.GetComponent<Image>();
            img.sprite = ProceduralArt.RoundedRectSprite(64, 24);
            img.type = Image.Type.Sliced;
            img.color = color;
            img.raycastTarget = false;

            float dur = 0.42f;
            float elapsed = 0f;
            while (elapsed < dur)
            {
                elapsed += Time.unscaledDeltaTime;
                float u = Mathf.Clamp01(elapsed / dur);
                rt.localScale = new Vector3(Mathf.Lerp(0.25f, 1.35f, Mathf.Sin(u * Mathf.PI)), 1f, 1f);
                var c = color;
                c.a = Mathf.Sin(u * Mathf.PI) * 0.82f;
                img.color = c;
                yield return null;
            }
            Destroy(go);
        }

        /// <summary>
        /// Full bespoke multi-element & Pair Reaction spell visual choreography!
        /// </summary>
        public IEnumerator CastElementalSpellFx(Vector2 fromPos, Vector2 toPos, Element primary, Element? secondary, PairReaction reaction, bool surged)
        {
            ProceduralSfx.Instance?.PlayCastElement(primary);
            Color c1 = UiFactory.ElementColor(primary);
            Color c2 = secondary.HasValue ? UiFactory.ElementColor(secondary.Value) : Color.Lerp(c1, Color.white, 0.5f);

            // Radiance slams a vertical Pillar of Light from the heavens!
            if (primary == Element.Radiance && !secondary.HasValue)
            {
                SpawnLightPillar(toPos, c1);
                SpawnImpactRing(toPos, c1, 2.8f, 0.42f);
                SpawnParticleBurst(toPos, c1, surged ? 26 : 16, diamonds: false, speed: 320f);
                yield return new WaitForSecondsRealtime(0.26f);
                ProceduralSfx.Instance?.PlayImpact();
                yield break;
            }

            // Void implodes inward first before snapping outward!
            if (primary == Element.Void && !secondary.HasValue)
            {
                SpawnImpactRing(toPos, c1, 2.8f, 0.24f, implode: true);
            }

            // Launch comet(s) — dual braided comets for Pair Reactions!
            if (secondary.HasValue)
            {
                StartCoroutine(LaunchComet(fromPos, toPos, c2, -75f, 0.25f, primary == Element.Frost));
            }
            yield return LaunchComet(fromPos, toPos, c1, 68f, 0.25f, primary == Element.Frost);

            // Impact explosion tailored by element!
            ProceduralSfx.Instance?.PlayImpact();
            SpawnImpactRing(toPos, c1, surged ? 3.2f : 2.3f, 0.36f);
            if (secondary.HasValue)
                SpawnImpactRing(toPos, c2, 3.0f, 0.44f);

            bool shardFx = primary == Element.Frost || secondary == Element.Frost;
            SpawnParticleBurst(toPos, c1, surged ? 26 : 16, diamonds: shardFx, speed: surged ? 440f : 320f);
            if (secondary.HasValue)
                SpawnParticleBurst(toPos, c2, 14, diamonds: !shardFx, speed: 380f);

            if (reaction != PairReaction.None)
            {
                SpawnFloatingText(new Vector2(0f, 165f), $"★ {CatalogInfo.ReactionName(reaction).ToUpper()}! ★",
                    Color.Lerp(c1, new Color(1f, 0.90f, 0.42f, 1f), 0.55f), 36, 65f, 1.15f);
                Shake(13f, 0.26f);
            }
        }

        private IEnumerator LaunchComet(Vector2 fromPos, Vector2 toPos, Color color, float arcHeight, float dur, bool diamond)
        {
            if (_fxRoot == null) yield break;

            var go = new GameObject("Comet", typeof(RectTransform), typeof(Image));
            go.transform.SetParent(_fxRoot, false);
            var rt = go.GetComponent<RectTransform>();
            rt.sizeDelta = new Vector2(74f, 74f);
            rt.anchoredPosition = fromPos;
            var img = go.GetComponent<Image>();
            img.sprite = ProceduralArt.CircleSprite(64, softGlow: true);
            img.color = color;
            img.raycastTarget = false;

            var core = new GameObject("Core", typeof(RectTransform), typeof(Image));
            core.transform.SetParent(go.transform, false);
            var cRt = core.GetComponent<RectTransform>();
            cRt.sizeDelta = new Vector2(30f, 30f);
            var cImg = core.GetComponent<Image>();
            cImg.sprite = diamond ? ProceduralArt.DiamondShardSprite(48) : ProceduralArt.SparkStarSprite(64);
            cImg.color = Color.Lerp(color, Color.white, 0.78f);
            cImg.raycastTarget = false;

            Vector2 mid = (fromPos + toPos) * 0.5f + new Vector2(0f, arcHeight);
            float elapsed = 0f;
            float nextTrail = 0f;
            while (elapsed < dur)
            {
                elapsed += Time.unscaledDeltaTime;
                float u = Mathf.Clamp01(elapsed / dur);
                Vector2 p = (1 - u) * (1 - u) * fromPos + 2 * (1 - u) * u * mid + u * u * toPos;
                rt.anchoredPosition = p;
                rt.localScale = Vector3.one * (1f + Mathf.Sin(u * Mathf.PI) * 0.42f);
                cRt.Rotate(0f, 0f, 480f * Time.unscaledDeltaTime);

                if (elapsed >= nextTrail)
                {
                    nextTrail += 0.032f;
                    SpawnParticleBurst(p, color, 2, diamond, 90f, 0.24f);
                }
                yield return null;
            }
            Destroy(go);
        }

        public void SpawnShatterBurst(Vector2 targetPos)
        {
            ProceduralSfx.Instance?.PlayShatter();
            Shake(16f, 0.30f);
            SpawnImpactRing(targetPos, new Color(0.55f, 0.94f, 1f, 1f), 3.4f, 0.42f);
            SpawnParticleBurst(targetPos, new Color(0.62f, 0.95f, 1f, 1f), 26, diamonds: true, speed: 460f, dur: 0.65f);
            SpawnFloatingText(targetPos + new Vector2(0f, 108f), "★ SHATTER x1.5! ★", new Color(0.72f, 0.96f, 1f, 1f), 36, 90f, 1.2f);
        }

        public void SpawnChainCallout(int chain)
        {
            if (_fxRoot == null || chain < 2) return;
            Color gold = new Color(1f, 0.90f, 0.38f, 1f);
            SpawnParticleBurst(new Vector2(0f, 195f), gold, 14, diamonds: false, speed: 240f, dur: 0.45f);
            SpawnFloatingText(new Vector2(0f, 200f), $"✦ ALCHEMY CHAIN x{chain}  (+{chain - 1} PWR) ✦", gold, 30, 52f, 1.05f);
        }

        public void SpawnGlassCrack(Vector2 pos)
        {
            ProceduralSfx.Instance?.PlayShatter();
            Shake(12f, 0.24f);
            SpawnParticleBurst(pos, new Color(0.86f, 0.96f, 1f, 1f), 20, diamonds: true, speed: 340f, dur: 0.58f);
            SpawnFloatingText(pos + new Vector2(0f, 82f), "GLASS CRACKED (-1 TIER)!", new Color(1f, 0.62f, 0.62f, 1f), 26, 70f, 1.15f);
        }

        public void SpawnAmplifyWave(Vector2 trayPos, int boost)
        {
            ProceduralSfx.Instance?.PlayLawSealed();
            Color gold = new Color(1f, 0.86f, 0.34f, 1f);
            SpawnImpactRing(trayPos, gold, 3.0f, 0.44f);
            SpawnParticleBurst(trayPos, gold, 22, diamonds: false, speed: 320f, dur: 0.52f);
            SpawnFloatingText(trayPos + new Vector2(0f, 90f), $"✦ ALL TRAY DICE +{boost}! ✦", gold, 32, 65f, 1.1f);
        }

        public IEnumerator RollDiceSequence(List<int> finalRolls, List<int> sides, List<Element> elements, bool surged, Vector2 centerPos)
        {
            if (_fxRoot == null || finalRolls == null || finalRolls.Count == 0) yield break;

            ProceduralSfx.Instance?.PlayDiceClatter();
            var dieObjs = new List<GameObject>();
            var dieTexts = new List<Text>();
            var dieRts = new List<RectTransform>();
            var targetOffsets = new List<Vector2>();

            float spacing = 132f;
            float startX = -((finalRolls.Count - 1) * spacing * 0.5f);

            for (int i = 0; i < finalRolls.Count; i++)
            {
                Element el = i < elements.Count ? elements[i] : Element.Fire;
                int s = i < sides.Count ? sides[i] : 6;
                Color col = UiFactory.ElementColor(el);

                var go = new GameObject("RolledDie_" + i, typeof(RectTransform), typeof(RawImage), typeof(Shadow));
                go.transform.SetParent(_fxRoot, false);
                var rt = go.GetComponent<RectTransform>();
                rt.sizeDelta = new Vector2(114f, 114f);
                Vector2 endPos = centerPos + new Vector2(startX + i * spacing, 0f);
                rt.anchoredPosition = endPos + new Vector2(0f, -95f);

                var raw = go.GetComponent<RawImage>();
                raw.texture = ProceduralArt.PolyhedralDieTexture(s, col, surged);
                raw.raycastTarget = false;
                var sh = go.GetComponent<Shadow>();
                sh.effectColor = new Color(0f, 0f, 0f, 0.65f);
                sh.effectDistance = new Vector2(0f, -10f);

                var num = UiFactory.Label(go.transform, "Num", "?", 40, Color.white, TextAnchor.MiddleCenter, true);
                num.raycastTarget = false;
                UiFactory.Stretch(num.rectTransform, 0, 0);
                var ol = num.gameObject.AddComponent<Outline>();
                ol.effectColor = new Color(0f, 0f, 0f, 0.94f);
                ol.effectDistance = new Vector2(2.2f, -2.2f);

                dieObjs.Add(go);
                dieTexts.Add(num);
                dieRts.Add(rt);
                targetOffsets.Add(endPos);
            }

            float tumbleDur = 0.36f;
            float elapsed = 0f;
            float nextTick = 0f;
            while (elapsed < tumbleDur)
            {
                elapsed += Time.unscaledDeltaTime;
                float u = Mathf.Clamp01(elapsed / tumbleDur);
                float bounce = Mathf.Abs(Mathf.Sin(u * Mathf.PI * 2.5f)) * (1f - u) * 62f;

                for (int i = 0; i < dieRts.Count; i++)
                {
                    dieRts[i].anchoredPosition = Vector2.Lerp(targetOffsets[i] + new Vector2(0f, -75f), targetOffsets[i], u) + new Vector2(0f, bounce);
                    dieRts[i].localRotation = Quaternion.Euler(0f, 0f, Mathf.Lerp(280f * (i % 2 == 0 ? 1 : -1), 0f, u));
                }

                if (elapsed >= nextTick)
                {
                    nextTick += 0.052f;
                    for (int i = 0; i < dieTexts.Count; i++)
                    {
                        int s = i < sides.Count ? sides[i] : 6;
                        dieTexts[i].text = UnityEngine.Random.Range(1, s + 1).ToString();
                    }
                }
                yield return null;
            }

            for (int i = 0; i < dieTexts.Count; i++)
            {
                dieTexts[i].text = finalRolls[i].ToString();
                dieRts[i].anchoredPosition = targetOffsets[i];
                dieRts[i].localRotation = Quaternion.identity;
                dieRts[i].localScale = Vector3.one * 1.36f;
                Color c = surged ? new Color(1f, 0.88f, 0.32f, 1f) : UiFactory.ElementColor(elements[Math.Min(i, elements.Count - 1)]);
                SpawnImpactRing(targetOffsets[i], c, surged ? 2.8f : 1.6f, 0.34f);
                SpawnParticleBurst(targetOffsets[i], c, surged ? 22 : 8, false, surged ? 400f : 220f, 0.45f);
            }

            if (surged)
            {
                ProceduralSfx.Instance?.PlaySurge();
                Shake(16f, 0.30f);
                SpawnFloatingText(centerPos + new Vector2(0f, 94f), "★ NATURAL SURGE! (+50%) ★", new Color(1f, 0.92f, 0.32f, 1f), 36, 75f, 1.15f);
            }

            float hold = surged ? 0.44f : 0.28f;
            float hElapsed = 0f;
            while (hElapsed < hold)
            {
                hElapsed += Time.unscaledDeltaTime;
                float s = Mathf.Lerp(1.36f, 1.0f, Mathf.Clamp01(hElapsed / 0.14f));
                for (int i = 0; i < dieRts.Count; i++) dieRts[i].localScale = Vector3.one * s;
                yield return null;
            }

            foreach (var go in dieObjs) Destroy(go);
        }
    }
}
