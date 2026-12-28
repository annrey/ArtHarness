#if UNITY_EDITOR
using System;
using System.IO;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

/// <summary>
/// ArtHarness P4 Unity Editor AssetPostprocessor template (hardened).
/// Place under Assets/Editor/ to automatically check ArtHarness provenance.json,
/// verdict.json, delivery_receipt.json SHA-256 hash chain, and G-3D-TEX contract hints.
/// </summary>
public class ArtHarnessAssetPostprocessor : AssetPostprocessor
{
    [Serializable]
    private class LicenseDto { public string status; }

    [Serializable]
    private class ContentCredentialsDto { public string implicit_label_status; }

    [Serializable]
    private class ProvenanceDto
    {
        public string file_sha256;
        public LicenseDto license;
        public ContentCredentialsDto content_credentials;
    }

    [Serializable]
    private class HumanOverrideDto { public string decision; }

    [Serializable]
    private class RuleResultDto
    {
        public string rule_id;
        public int expected;
    }

    [Serializable]
    private class VerdictDto
    {
        public string overall_status;
        public string asset_file_sha256;
        public HumanOverrideDto[] human_overrides;
        public RuleResultDto[] rule_results;
    }

    [Serializable]
    private class DeliveryReceiptDto
    {
        public string source_sha256;
        public string delivered_sha256;
    }

    private void OnPreprocessTexture()
    {
        var result = ValidateMetadata(assetPath);
        LogResult(assetPath, result);

        var importer = assetImporter as TextureImporter;
        if (importer != null && result.MaxTexturePx > 0 && importer.maxTextureSize > result.MaxTexturePx)
        {
            Debug.LogWarning($"[ArtHarness] {assetPath}: maxTextureSize ({importer.maxTextureSize}) exceeds G-3D-TEX contract ({result.MaxTexturePx}).");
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

    private static string ComputeSha256(string fullPath)
    {
        using (var sha = SHA256.Create())
        using (var stream = File.OpenRead(fullPath))
        {
            var hash = sha.ComputeHash(stream);
            return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
        }
    }

    private static GateResult ValidateMetadata(string unityAssetPath)
    {
        var fullPath = Path.GetFullPath(unityAssetPath);
        var metaDir = ResolveMetaDir(unityAssetPath);
        var provPath = Path.Combine(metaDir, "provenance.json");
        var vrdPath = Path.Combine(metaDir, "verdict.json");
        var receiptPath = Path.Combine(metaDir, "delivery_receipt.json");
        var warnings = "";
        var maxTex = 0;

        if (!File.Exists(provPath))
        {
            return GateResult.Block("missing_provenance_json");
        }
        var prov = JsonUtility.FromJson<ProvenanceDto>(File.ReadAllText(provPath));
        var licStatus = prov?.license?.status ?? "";
        if (string.IsNullOrWhiteSpace(licStatus) ||
            licStatus == "unknown" ||
            licStatus == "observation_only")
        {
            return GateResult.Block($"invalid_license_status:{licStatus}");
        }

        var impStatus = prov?.content_credentials?.implicit_label_status ?? "pending";
        if (impStatus != "embedded" && impStatus != "preserved")
        {
            warnings = "implicit_ai_label_pending";
        }

        if (!File.Exists(vrdPath))
        {
            return GateResult.Block("missing_verdict_json");
        }
        var vrd = JsonUtility.FromJson<VerdictDto>(File.ReadAllText(vrdPath));
        if (vrd == null)
        {
            return GateResult.Block("invalid_verdict_json");
        }

        // SHA-256 hash-chain check (source file OR labeled delivery via delivery_receipt.json)
        if (File.Exists(fullPath))
        {
            var actualSha = ComputeSha256(fullPath);
            var directMatch = actualSha == (vrd.asset_file_sha256 ?? "").ToLowerInvariant() &&
                              actualSha == (prov.file_sha256 ?? "").ToLowerInvariant();
            var receiptMatch = false;
            if (!directMatch && File.Exists(receiptPath))
            {
                var receipt = JsonUtility.FromJson<DeliveryReceiptDto>(File.ReadAllText(receiptPath));
                if (receipt != null)
                {
                    receiptMatch =
                        actualSha == (receipt.delivered_sha256 ?? "").ToLowerInvariant() &&
                        (receipt.source_sha256 ?? "").ToLowerInvariant() == (vrd.asset_file_sha256 ?? "").ToLowerInvariant() &&
                        (receipt.source_sha256 ?? "").ToLowerInvariant() == (prov.file_sha256 ?? "").ToLowerInvariant();
                }
            }
            if (!directMatch && !receiptMatch)
            {
                return GateResult.Block("sha256_mismatch_with_verdict_or_provenance");
            }
        }

        if (vrd.rule_results != null)
        {
            foreach (var rr in vrd.rule_results)
            {
                if (rr != null && rr.rule_id == "G-3D-TEX" && rr.expected > 0)
                {
                    maxTex = rr.expected;
                    break;
                }
            }
        }

        var hasException = false;
        if (vrd.human_overrides != null)
        {
            foreach (var ov in vrd.human_overrides)
            {
                if (ov != null && ov.decision == "approve_exception")
                {
                    hasException = true;
                    break;
                }
            }
        }

        var overall = vrd.overall_status ?? "untested";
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
