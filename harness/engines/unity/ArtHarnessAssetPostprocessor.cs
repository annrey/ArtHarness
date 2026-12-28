#if UNITY_EDITOR
using System;
using System.IO;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;

/// <summary>
/// ArtHarness P4 Unity Editor AssetPostprocessor template.
/// Place under Assets/Editor/ to automatically check ArtHarness provenance.json
/// and verdict.json when textures or 3D models are imported into Unity.
/// </summary>
public class ArtHarnessAssetPostprocessor : AssetPostprocessor
{
    private void OnPreprocessTexture()
    {
        var result = ValidateMetadata(assetPath);
        LogResult(assetPath, result);

        var importer = assetImporter as TextureImporter;
        if (importer != null && result.MaxTexturePx > 0 && importer.maxTextureSize > result.MaxTexturePx)
        {
            Debug.LogWarning($"[ArtHarness] {assetPath}: maxTextureSize ({importer.maxTextureSize}) exceeds contract ({result.MaxTexturePx}).");
        }
    }

    private void OnPreprocessModel()
    {
        var result = ValidateMetadata(assetPath);
        LogResult(assetPath, result);
    }

    private static void OnPostprocessAllAssets(
        string[] importedAssets,
        string[] deletedAssets,
        string[] movedAssets,
        string[] movedFromAssetPaths)
    {
        foreach (var path in importedAssets)
        {
            if (path.EndsWith(".png", StringComparison.OrdinalIgnoreCase) ||
                path.EndsWith(".jpg", StringComparison.OrdinalIgnoreCase) ||
                path.EndsWith(".jpeg", StringComparison.OrdinalIgnoreCase) ||
                path.EndsWith(".glb", StringComparison.OrdinalIgnoreCase) ||
                path.EndsWith(".gltf", StringComparison.OrdinalIgnoreCase))
            {
                var result = ValidateMetadata(path);
                if (!result.Allowed)
                {
                    Debug.LogError($"[ArtHarness] Import gate BLOCKED '{path}': {result.Summary}");
                }
            }
        }
    }

    private static void LogResult(string path, GateResult result)
    {
        if (!result.Allowed)
        {
            Debug.LogError($"[ArtHarness] BLOCK {path}: {result.Summary}");
        }
        else if (!string.IsNullOrEmpty(result.Warning))
        {
            Debug.LogWarning($"[ArtHarness] WARN {path}: {result.Warning}");
        }
    }

    private static string ResolveMetaDir(string unityAssetPath)
    {
        var fullPath = Path.GetFullPath(unityAssetPath);
        var parent = Path.GetDirectoryName(fullPath);
        if (parent == null) return string.Empty;

        if (File.Exists(Path.Combine(parent, "verdict.json")) ||
            File.Exists(Path.Combine(parent, "provenance.json")))
        {
            return parent;
        }

        if (Path.GetFileName(parent).Equals("export", StringComparison.OrdinalIgnoreCase))
        {
            var upper = Directory.GetParent(parent)?.FullName;
            if (upper != null &&
                (File.Exists(Path.Combine(upper, "verdict.json")) ||
                 File.Exists(Path.Combine(upper, "provenance.json"))))
            {
                return upper;
            }
        }
        return parent;
    }

    private static string ExtractJsonString(string json, string key)
    {
        var match = Regex.Match(json, $"\"{Regex.Escape(key)}\"\\s*:\\s*\"([^\"]*)\"");
        return match.Success ? match.Groups[1].Value : string.Empty;
    }

    private static GateResult ValidateMetadata(string unityAssetPath)
    {
        var metaDir = ResolveMetaDir(unityAssetPath);
        var provPath = Path.Combine(metaDir, "provenance.json");
        var vrdPath = Path.Combine(metaDir, "verdict.json");
        var warnings = "";
        var maxTex = 0;

        if (!File.Exists(provPath))
        {
            return GateResult.Block("missing_provenance_json");
        }
        var provJson = File.ReadAllText(provPath);
        var licStatus = ExtractJsonString(provJson, "status");
        if (string.IsNullOrWhiteSpace(licStatus) ||
            licStatus == "unknown" ||
            licStatus == "observation_only")
        {
            return GateResult.Block($"invalid_license_status:{licStatus}");
        }

        var impStatus = ExtractJsonString(provJson, "implicit_label_status");
        if (impStatus != "embedded" && impStatus != "preserved")
        {
            warnings = "implicit_ai_label_pending";
        }

        if (!File.Exists(vrdPath))
        {
            return GateResult.Block("missing_verdict_json");
        }
        var vrdJson = File.ReadAllText(vrdPath);
        var overall = ExtractJsonString(vrdJson, "overall_status");
        var hasException = Regex.IsMatch(vrdJson, "\"decision\"\\s*:\\s*\"approve_exception\"");

        if (overall == "pass")
        {
            return GateResult.Allow(warnings, maxTex);
        }
        if (overall == "warn")
        {
            warnings = string.IsNullOrEmpty(warnings) ? "verdict_status_warn" : $"{warnings}; verdict_status_warn";
            return GateResult.Allow(warnings, maxTex);
        }
        if (hasException)
        {
            warnings = string.IsNullOrEmpty(warnings)
                ? "approved_exception_override_used"
                : $"{warnings}; approved_exception_override_used";
            return GateResult.Allow(warnings, maxTex);
        }

        return GateResult.Block($"verdict_not_approved:{overall}");
    }

    private struct GateResult
    {
        public bool Allowed;
        public string Summary;
        public string Warning;
        public int MaxTexturePx;

        public static GateResult Allow(string warning, int maxTex) =>
            new GateResult { Allowed = true, Summary = "ok", Warning = warning, MaxTexturePx = maxTex };

        public static GateResult Block(string reason) =>
            new GateResult { Allowed = false, Summary = reason, Warning = string.Empty, MaxTexturePx = 0 };
    }
}
#endif
