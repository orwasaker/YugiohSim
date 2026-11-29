extends SceneTree

const FieldSpellAssets = preload("res://field_spell_assets.gd")


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		push_error("A Field Spell catalog is required.")
		quit(2)
		return
	var catalog = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	if not catalog is Array:
		push_error("Unable to read the Field Spell catalog.")
		quit(2)
		return
	var generator := FieldSpellAssets.new()
	var totals := {"cards": catalog.size(), "generated": 0, "existing": 0, "failed": 0}
	for card in catalog:
		var status := generator.ensure(card, "--regenerate" in args, "--title-only" in args)
		for result in status.values():
			var category: String = result if result in ["generated", "existing"] else "failed"
			totals[category] += 1
		print("%d %s %s" % [int(card.id), card.name, JSON.stringify(status)])
	print("Totals %s" % JSON.stringify(totals))
	quit(1 if totals.failed > 0 else 0)
