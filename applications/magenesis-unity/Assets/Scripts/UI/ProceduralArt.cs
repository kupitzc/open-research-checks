using System;
using System.Collections.Generic;
using UnityEngine;
using Magenesis.Core;

namespace Magenesis.UI
{
    /// <summary>
    /// Generates crisp anti-aliased tabletop textures at runtime:
    /// rounded frames, glows, rotating arcane sigils, spark/shard particles,
    /// custom illustrated Map Node icons, and faceted polyhedral dice (d4/d6/d8/d10/d12).
    /// </summary>
    public static class ProceduralArt
    {
        private static readonly Dictionary<string, Sprite> SpriteCache = new Dictionary<string, Sprite>();
        private static readonly Dictionary<string, Texture2D> TexCache = new Dictionary<string, Texture2D>();

        public static Sprite RoundedRectSprite(int size = 64, int radius = 14)
        {
            string key = $"rrect_{size}_{radius}";
            if (SpriteCache.TryGetValue(key, out var cached)) return cached;

            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[size * size];
            float r = radius;
            float inner = size - r;

            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    float dx = x < r ? r - x : (x >= inner ? x - inner + 1f : 0f);
                    float dy = y < r ? r - y : (y >= inner ? y - inner + 1f : 0f);
                    float dist = Mathf.Sqrt(dx * dx + dy * dy);
                    float alpha = Mathf.Clamp01((r + 0.5f - dist) * 1.3f);
                    pixels[y * size + x] = new Color(1f, 1f, 1f, alpha);
                }
            }
            tex.SetPixels(pixels);
            tex.Apply();

            var sp = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f), 100f, 0, SpriteMeshType.FullRect, new Vector4(radius, radius, radius, radius));
            SpriteCache[key] = sp;
            return sp;
        }

        public static Sprite CircleSprite(int size = 64, bool softGlow = false)
        {
            string key = $"circ_{size}_{softGlow}";
            if (SpriteCache.TryGetValue(key, out var cached)) return cached;

            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[size * size];
            float c = (size - 1) * 0.5f;
            float r = size * 0.46f;

            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    float d = Vector2.Distance(new Vector2(x, y), new Vector2(c, c));
                    float a = softGlow
                        ? Mathf.Pow(Mathf.Clamp01(1f - d / (size * 0.5f)), 2.0f)
                        : Mathf.Clamp01((r - d) * 1.4f);
                    pixels[y * size + x] = new Color(1f, 1f, 1f, a);
                }
            }
            tex.SetPixels(pixels);
            tex.Apply();
            var sp = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            SpriteCache[key] = sp;
            return sp;
        }

        public static Sprite RingSprite(int size = 96, float thickness = 0.12f)
        {
            string key = $"ring_{size}_{thickness:F2}";
            if (SpriteCache.TryGetValue(key, out var cached)) return cached;

            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[size * size];
            float c = (size - 1) * 0.5f;
            float outer = size * 0.47f;
            float inner = outer * (1f - thickness);

            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    float d = Vector2.Distance(new Vector2(x, y), new Vector2(c, c));
                    float aOuter = Mathf.Clamp01((outer - d) * 1.2f);
                    float aInner = Mathf.Clamp01((d - inner) * 1.2f);
                    pixels[y * size + x] = new Color(1f, 1f, 1f, aOuter * aInner);
                }
            }
            tex.SetPixels(pixels);
            tex.Apply();
            var sp = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            SpriteCache[key] = sp;
            return sp;
        }

        public static Sprite SparkStarSprite(int size = 64)
        {
            const string key = "spark_star";
            if (SpriteCache.TryGetValue(key, out var cached)) return cached;

            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
            {
                float ny = (y / (float)(size - 1)) * 2f - 1f;
                for (int x = 0; x < size; x++)
                {
                    float nx = (x / (float)(size - 1)) * 2f - 1f;
                    float ax = Mathf.Abs(nx);
                    float ay = Mathf.Abs(ny);
                    // Crisp 4-point arcane star + soft center core
                    float star = Mathf.Clamp01(1f - Mathf.Pow(ax, 0.55f) - Mathf.Pow(ay, 0.55f));
                    float core = Mathf.Pow(Mathf.Clamp01(1f - Mathf.Sqrt(nx * nx + ny * ny) * 1.3f), 2f);
                    float a = Mathf.Clamp01(Mathf.Max(star * 1.3f, core));
                    pixels[y * size + x] = new Color(1f, 1f, 1f, a);
                }
            }
            tex.SetPixels(pixels);
            tex.Apply();
            var sp = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            SpriteCache[key] = sp;
            return sp;
        }

        public static Sprite DiamondShardSprite(int size = 48)
        {
            const string key = "diamond_shard";
            if (SpriteCache.TryGetValue(key, out var cached)) return cached;

            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
            {
                float ny = (y / (float)(size - 1)) * 2f - 1f;
                for (int x = 0; x < size; x++)
                {
                    float nx = (x / (float)(size - 1)) * 2f - 1f;
                    float d = Mathf.Abs(nx) * 1.55f + Mathf.Abs(ny);
                    float a = Mathf.Clamp01((0.92f - d) * 12f);
                    float shade = nx < 0 ? 1f : 0.78f;
                    pixels[y * size + x] = new Color(shade, shade, 1f, a);
                }
            }
            tex.SetPixels(pixels);
            tex.Apply();
            var sp = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            SpriteCache[key] = sp;
            return sp;
        }

        /// <summary>
        /// Intricate rotating Runic Sigil circle with double rings, cardinal stars, and geometric hexagram lines.
        /// Used for Boss Grammar Shields, Title screen astrolabe, and high-power spell casts.
        /// </summary>
        public static Sprite ArcaneSigilSprite(int size = 256)
        {
            const string key = "arcane_sigil_256";
            if (SpriteCache.TryGetValue(key, out var cached)) return cached;

            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[size * size];

            for (int py = 0; py < size; py++)
            {
                float ny = (py / (float)(size - 1)) * 2f - 1f;
                for (int px = 0; px < size; px++)
                {
                    float nx = (px / (float)(size - 1)) * 2f - 1f;
                    float r = Mathf.Sqrt(nx * nx + ny * ny);
                    float ang = Mathf.Atan2(ny, nx);

                    float a = 0f;
                    // Outer thin double ring
                    a = Mathf.Max(a, Band(r, 0.92f, 0.024f));
                    a = Mathf.Max(a, Band(r, 0.80f, 0.016f));
                    a = Mathf.Max(a, Band(r, 0.50f, 0.014f));

                    // 12 radial rune tick marks between 0.80 and 0.92
                    if (r >= 0.80f && r <= 0.92f)
                    {
                        float sector = Mathf.Abs(Mathf.Sin(ang * 6f));
                        if (sector < 0.14f) a = Mathf.Max(a, 0.88f);
                    }

                    // Inscribed hexagram (two rotated triangles inside r=0.80)
                    float tri1 = Mathf.Abs(TriangleSdf(new Vector2(nx, ny), 0.78f, 0f));
                    float tri2 = Mathf.Abs(TriangleSdf(new Vector2(nx, ny), 0.78f, Mathf.PI));
                    a = Mathf.Max(a, Mathf.Clamp01((0.022f - tri1) * 45f) * 0.72f);
                    a = Mathf.Max(a, Mathf.Clamp01((0.022f - tri2) * 45f) * 0.72f);

                    // 6 orbiting star gems on the outer ring
                    for (int k = 0; k < 6; k++)
                    {
                        float ka = k * Mathf.PI / 3f;
                        float dx = nx - Mathf.Cos(ka) * 0.86f;
                        float dy = ny - Mathf.Sin(ka) * 0.86f;
                        float d = Mathf.Sqrt(dx * dx + dy * dy);
                        a = Mathf.Max(a, Mathf.Clamp01((0.055f - d) * 28f));
                    }

                    pixels[py * size + px] = new Color(1f, 1f, 1f, Mathf.Clamp01(a));
                }
            }
            tex.SetPixels(pixels);
            tex.Apply();
            var sp = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            SpriteCache[key] = sp;
            return sp;
        }

        /// <summary>
        /// Custom crisp vector-rendered Map Node Icons so the Slay-the-Spire branching map has unmistakable iconic silhouettes.
        /// </summary>
        public static Texture2D MapNodeIconTexture(MapNodeType type, Color tint)
        {
            string key = $"mapicon_{type}_{ColorUtility.ToHtmlStringRGB(tint)}";
            if (TexCache.TryGetValue(key, out var cached)) return cached;

            const int N = 96;
            var tex = new Texture2D(N, N, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[N * N];

            for (int py = 0; py < N; py++)
            {
                float y = (py / (float)(N - 1)) * 2f - 1f;
                for (int px = 0; px < N; px++)
                {
                    float x = (px / (float)(N - 1)) * 2f - 1f;
                    var p = new Vector2(x, y);
                    float a = 0f;

                    switch (type)
                    {
                        case MapNodeType.Skirmish: // Crossed twin blades
                        {
                            float b1 = SegmentDist(p, new Vector2(-0.58f, -0.58f), new Vector2(0.62f, 0.62f));
                            float b2 = SegmentDist(p, new Vector2(0.58f, -0.58f), new Vector2(-0.62f, 0.62f));
                            float g1 = SegmentDist(p, new Vector2(-0.48f, -0.22f), new Vector2(-0.22f, -0.48f));
                            float g2 = SegmentDist(p, new Vector2(0.48f, -0.22f), new Vector2(0.22f, -0.48f));
                            a = Mathf.Max(Stroke(b1, 0.085f), Stroke(b2, 0.085f));
                            a = Mathf.Max(a, Mathf.Max(Stroke(g1, 0.06f), Stroke(g2, 0.06f)));
                            break;
                        }
                        case MapNodeType.RivalWizard: // Pointed Wizard Hat + glowing brim & star!
                        {
                            float brim = SegmentDist(p, new Vector2(-0.74f, -0.34f), new Vector2(0.74f, -0.34f));
                            float leftCone = SegmentDist(p, new Vector2(-0.44f, -0.34f), new Vector2(0.06f, 0.72f));
                            float rightCone = SegmentDist(p, new Vector2(0.44f, -0.34f), new Vector2(0.06f, 0.72f));
                            float inside = (y >= -0.34f && y <= 0.72f && Mathf.Abs(x - (0.06f * (y + 0.34f) / 1.06f)) < (0.44f * (0.72f - y) / 1.06f)) ? 0.75f : 0f;
                            a = Mathf.Max(inside, Mathf.Max(Stroke(brim, 0.11f), Mathf.Max(Stroke(leftCone, 0.07f), Stroke(rightCone, 0.07f))));
                            // Glowing hat-band star
                            float dStar = Vector2.Distance(p, new Vector2(0f, -0.10f));
                            if (dStar < 0.14f) a = 1f;
                            break;
                        }
                        case MapNodeType.Forge: // Blacksmith Anvil + rising spark flame
                        {
                            bool top = y >= -0.10f && y <= 0.22f && x >= -0.64f && x <= 0.66f && (x < 0.35f || y > -0.10f + (x - 0.35f) * 0.5f);
                            bool stem = y >= -0.44f && y <= -0.08f && Mathf.Abs(x) <= 0.26f;
                            bool baseBar = y >= -0.62f && y <= -0.42f && Mathf.Abs(x) <= 0.54f;
                            float flame = Mathf.Clamp01(1f - Vector2.Distance(new Vector2(x * 1.4f, y - 0.52f), Vector2.zero) * 3.4f);
                            a = (top || stem || baseBar) ? 1f : flame;
                            break;
                        }
                        case MapNodeType.Event: // All-Seeing Arcane Star / Eye
                        {
                            float eyeTop = Mathf.Abs(y - (0.42f - 0.68f * x * x));
                            float eyeBot = Mathf.Abs(y + (0.42f - 0.68f * x * x));
                            float mask = Mathf.Abs(x) <= 0.78f ? 1f : 0f;
                            float iris = Band(Vector2.Distance(p, Vector2.zero), 0.22f, 0.07f);
                            float pupil = Mathf.Clamp01((0.12f - Vector2.Distance(p, Vector2.zero)) * 20f);
                            a = Mathf.Max(Mathf.Max(Stroke(eyeTop, 0.08f), Stroke(eyeBot, 0.08f)) * mask, Mathf.Max(iris, pupil));
                            break;
                        }
                        case MapNodeType.Merchant: // Gleaming Gold Coin with inner diamond gem
                        {
                            float d = Vector2.Distance(p, Vector2.zero);
                            float outer = Band(d, 0.64f, 0.12f);
                            float gem = Mathf.Clamp01((0.36f - (Mathf.Abs(x) * 1.3f + Mathf.Abs(y))) * 14f);
                            a = Mathf.Max(outer, gem);
                            break;
                        }
                        case MapNodeType.Boss: // 3-Peak Crown + Arcane Halo!
                        {
                            float baseBand = (y >= -0.52f && y <= -0.24f && Mathf.Abs(x) <= 0.66f) ? 1f : 0f;
                            float pL = SegmentDist(p, new Vector2(-0.62f, -0.26f), new Vector2(-0.68f, 0.44f));
                            float pM1 = SegmentDist(p, new Vector2(-0.68f, 0.44f), new Vector2(-0.26f, 0.04f));
                            float pM2 = SegmentDist(p, new Vector2(-0.26f, 0.04f), new Vector2(0f, 0.64f));
                            float pM3 = SegmentDist(p, new Vector2(0f, 0.64f), new Vector2(0.26f, 0.04f));
                            float pM4 = SegmentDist(p, new Vector2(0.26f, 0.04f), new Vector2(0.68f, 0.44f));
                            float pR = SegmentDist(p, new Vector2(0.68f, 0.44f), new Vector2(0.62f, -0.26f));
                            float crown = Mathf.Max(baseBand, Stroke(Mathf.Min(Mathf.Min(pL, pR), Mathf.Min(Mathf.Min(pM1, pM2), Mathf.Min(pM3, pM4))), 0.11f));
                            float jewel = Mathf.Clamp01((0.14f - Vector2.Distance(p, new Vector2(0f, 0.06f))) * 18f);
                            a = Mathf.Max(crown, jewel);
                            break;
                        }
                    }

                    Color col = Color.Lerp(tint, Color.white, 0.25f + (y + 1f) * 0.2f);
                    col.a = Mathf.Clamp01(a);
                    pixels[py * N + px] = col;
                }
            }
            tex.SetPixels(pixels);
            tex.Apply();
            TexCache[key] = tex;
            return tex;
        }

        public static Texture2D PolyhedralDieTexture(int sides, Color baseColor, bool goldenRim = false)
        {
            string key = $"die_{sides}_{ColorUtility.ToHtmlStringRGB(baseColor)}_{goldenRim}";
            if (TexCache.TryGetValue(key, out var cached)) return cached;

            const int N = 128;
            var tex = new Texture2D(N, N, TextureFormat.RGBA32, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            var pixels = new Color[N * N];

            Vector2[] verts = BuildDiePolygon(sides);
            Vector2[] innerVerts = new Vector2[verts.Length];
            for (int i = 0; i < verts.Length; i++)
                innerVerts[i] = verts[i] * 0.68f;

            Color lightFacet = Color.Lerp(baseColor, Color.white, 0.42f);
            Color midFacet = baseColor;
            Color darkFacet = Color.Lerp(baseColor, Color.black, 0.46f);
            Color rimColor = goldenRim ? new Color(1f, 0.90f, 0.40f, 1f) : Color.Lerp(baseColor, Color.white, 0.58f);

            for (int py = 0; py < N; py++)
            {
                float ny = (py / (float)(N - 1)) * 2f - 1f;
                for (int px = 0; px < N; px++)
                {
                    float nx = (px / (float)(N - 1)) * 2f - 1f;
                    var p = new Vector2(nx, ny);

                    float signedDist = SignedDistanceToConvexPolygon(p, verts);
                    if (signedDist > 0.04f)
                    {
                        pixels[py * N + px] = Color.clear;
                        continue;
                    }

                    float alpha = Mathf.Clamp01((0.02f - signedDist) * 32f);
                    if (signedDist > -0.085f)
                    {
                        var c = Color.Lerp(darkFacet, rimColor, 0.82f);
                        c.a = alpha;
                        pixels[py * N + px] = c;
                        continue;
                    }

                    float innerDist = SignedDistanceToConvexPolygon(p, innerVerts);
                    Color col;
                    if (innerDist <= 0f)
                    {
                        float grad = Mathf.Clamp01(0.5f + (ny - nx) * 0.35f);
                        col = Color.Lerp(midFacet, lightFacet, grad * 0.65f);
                        if (innerDist > -0.035f) col = Color.Lerp(col, Color.white, 0.28f);
                    }
                    else
                    {
                        float lightDot = Vector2.Dot(p.normalized, new Vector2(-0.55f, 0.83f));
                        col = lightDot > 0.15f
                            ? Color.Lerp(midFacet, lightFacet, 0.58f)
                            : (lightDot < -0.25f ? darkFacet : Color.Lerp(midFacet, darkFacet, 0.45f));
                    }

                    col.a = alpha;
                    pixels[py * N + px] = col;
                }
            }

            tex.SetPixels(pixels);
            tex.Apply();
            TexCache[key] = tex;
            return tex;
        }

        private static float Band(float val, float center, float halfWidth)
            => Mathf.Clamp01((halfWidth - Mathf.Abs(val - center)) * 45f);

        private static float Stroke(float dist, float radius)
            => Mathf.Clamp01((radius - dist) * 28f);

        private static float SegmentDist(Vector2 p, Vector2 a, Vector2 b)
        {
            Vector2 pa = p - a, ba = b - a;
            float h = Mathf.Clamp01(Vector2.Dot(pa, ba) / Mathf.Max(0.0001f, Vector2.Dot(ba, ba)));
            return (pa - ba * h).magnitude;
        }

        private static float TriangleSdf(Vector2 p, float r, float rotOffset)
        {
            var v = new Vector2[3];
            for (int i = 0; i < 3; i++)
            {
                float a = rotOffset + Mathf.PI * 0.5f - i * (2f * Mathf.PI / 3f);
                v[i] = new Vector2(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
            }
            return SignedDistanceToConvexPolygon(p, v);
        }

        private static Vector2[] BuildDiePolygon(int sides)
        {
            switch (sides)
            {
                case 4:
                    return new[] { new Vector2(0f, 0.88f), new Vector2(0.84f, -0.64f), new Vector2(-0.84f, -0.64f) };
                case 6:
                    return new[]
                    {
                        new Vector2(-0.70f, 0.78f), new Vector2(0.70f, 0.78f),
                        new Vector2(0.78f, 0.70f), new Vector2(0.78f, -0.70f),
                        new Vector2(0.70f, -0.78f), new Vector2(-0.70f, -0.78f),
                        new Vector2(-0.78f, -0.70f), new Vector2(-0.78f, 0.70f)
                    };
                case 8:
                    return new[] { new Vector2(0f, 0.90f), new Vector2(0.78f, 0f), new Vector2(0f, -0.90f), new Vector2(-0.78f, 0f) };
                case 10:
                    return new[] { new Vector2(0f, 0.92f), new Vector2(0.76f, 0.14f), new Vector2(0f, -0.90f), new Vector2(-0.76f, 0.14f) };
                default:
                {
                    int n = sides >= 20 ? 6 : 5;
                    var pts = new Vector2[n];
                    for (int i = 0; i < n; i++)
                    {
                        float a = Mathf.PI * 0.5f - i * (2f * Mathf.PI / n);
                        pts[i] = new Vector2(Mathf.Cos(a) * 0.86f, Mathf.Sin(a) * 0.86f);
                    }
                    return pts;
                }
            }
        }

        private static float SignedDistanceToConvexPolygon(Vector2 p, Vector2[] verts)
        {
            float maxDist = float.NegativeInfinity;
            int n = verts.Length;
            for (int i = 0; i < n; i++)
            {
                Vector2 a = verts[i];
                Vector2 b = verts[(i + 1) % n];
                Vector2 edge = b - a;
                Vector2 normal = new Vector2(-edge.y, edge.x).normalized;
                float d = Vector2.Dot(p - a, normal);
                if (d > maxDist) maxDist = d;
            }
            return maxDist;
        }
    }
}
