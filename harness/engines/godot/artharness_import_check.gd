@tool
extends EditorScenePostImport
## ArtHarness P4 Godot 4 Import Gate Template.
##
## Attach this script as a Post Import script on `.glb`/`.gltf` assets,
## or call `validate_asset_metadata(res_path)` from an EditorImportPlugin.
## Checks sibling `provenance.json` and `verdict.json` (walking up from `export/`).

const INVALID_LICENSES := ["", "unknown", "observation_only"]


func _post_import(scene: Node) -> Object:
	var source_file: String = get_source_file()
	var result: Dictionary = validate_asset_metadata(source_file)
	for msg in result["errors"]:
		push_error("[ArtHarness] BLOCK %s: %s" % [source_file, msg])
	for msg in result["warnings"]:
		push_warning("[ArtHarness] WARN %s: %s" % [source_file, msg])
	return scene


static func _resolve_meta_dir(source_file: String) -> String:
	var abs_path := ProjectSettings.globalize_path(source_file)
	var parent := abs_path.get_base_dir()
	if FileAccess.file_exists(parent.path_join("verdict.json")) or FileAccess.file_exists(parent.path_join("provenance.json")):
		return parent
	if parent.get_file() == "export":
		var upper := parent.get_base_dir()
		if FileAccess.file_exists(upper.path_join("verdict.json")) or FileAccess.file_exists(upper.path_join("provenance.json")):
			return upper
	return parent


static func _read_json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		return null
	var text := FileAccess.get_file_as_string(path)
	var json := JSON.new()
	if json.parse(text) != OK:
		return null
	return json.data


static func validate_asset_metadata(source_file: String) -> Dictionary:
	var errors: Array[String] = []
	var warnings: Array[String] = []
	var meta_dir := _resolve_meta_dir(source_file)

	var prov = _read_json(meta_dir.path_join("provenance.json"))
	if prov == null or typeof(prov) != TYPE_DICTIONARY:
		errors.append("missing_or_invalid_provenance_json")
	else:
		var lic: Dictionary = prov.get("license", {})
		var lic_status := str(lic.get("status", "")).strip_edges()
		if lic_status in INVALID_LICENSES:
			errors.append("invalid_license_status:" + lic_status)
		var cc: Dictionary = prov.get("content_credentials", {})
		var imp_status := str(cc.get("implicit_label_status", "pending"))
		if imp_status != "embedded" and imp_status != "preserved":
			warnings.append("implicit_ai_label_pending")

	var verdict = _read_json(meta_dir.path_join("verdict.json"))
	if verdict == null or typeof(verdict) != TYPE_DICTIONARY:
		errors.append("missing_or_invalid_verdict_json")
	else:
		var overall := str(verdict.get("overall_status", "untested"))
		var overrides: Array = verdict.get("human_overrides", [])
		var has_exception := false
		for ov in overrides:
			if typeof(ov) == TYPE_DICTIONARY and str(ov.get("decision", "")) == "approve_exception":
				has_exception = true
				break
		if overall == "pass":
			pass
		elif overall == "warn":
			warnings.append("verdict_status_warn")
		elif has_exception:
			warnings.append("approved_exception_override_used")
		else:
			errors.append("verdict_not_approved:" + overall)

	if prov != null and verdict != null and typeof(prov) == TYPE_DICTIONARY and typeof(verdict) == TYPE_DICTIONARY:
		var abs_path := ProjectSettings.globalize_path(source_file)
		if FileAccess.file_exists(abs_path):
			var actual_sha := FileAccess.get_sha256(abs_path).to_lower()
			var vrd_sha := str(verdict.get("asset_file_sha256", "")).to_lower()
			var prov_sha := str(prov.get("file_sha256", "")).to_lower()
			var direct_match := (actual_sha == vrd_sha and actual_sha == prov_sha)
			var receipt_match := false
			var receipt = _read_json(meta_dir.path_join("delivery_receipt.json"))
			if not direct_match and receipt != null and typeof(receipt) == TYPE_DICTIONARY:
				receipt_match = (
					actual_sha == str(receipt.get("delivered_sha256", "")).to_lower()
					and str(receipt.get("source_sha256", "")).to_lower() == vrd_sha
					and str(receipt.get("source_sha256", "")).to_lower() == prov_sha
				)
			if not direct_match and not receipt_match:
				errors.append("sha256_mismatch_with_verdict_or_provenance")

	return {
		"allowed": errors.is_empty(),
		"meta_dir": meta_dir,
		"errors": errors,
		"warnings": warnings,
	}
