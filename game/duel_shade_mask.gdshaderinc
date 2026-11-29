float duel_shade_mask(float y, float coverage) {
	const float feather = 0.06;
	float extent = mix(-feather, 0.5 + feather, coverage);
	return 1.0 - smoothstep(extent - feather, extent + feather, abs(y - 0.5));
}
