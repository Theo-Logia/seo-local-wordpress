<?php
/**
 * Étape facultative : déclarer l'entreprise en LocalBusiness dans Rank Math (réglage GLOBAL).
 *
 * Usage : wp eval-file local-business.php <workdir> [appliquer] --allow-root
 *   - sans « appliquer » : simulation, affiche l'état actuel et les valeurs prévues, n'écrit rien ;
 *   - avec « appliquer » : sauvegarde l'option rank-math-options-titles dans le workdir, puis
 *     écrit les valeurs et active le module Local SEO.
 *
 * Modifie le JSON-LD de TOUT le site : uniquement avec l'accord explicite du client.
 * Valeurs lues dans config.json > local_business (voir templates/config.example.json) :
 *   type (sous-type schema.org proposé par Rank Math, ex. HomeAndConstructionBusiness), name,
 *   address {streetAddress, addressLocality, postalCode, addressRegion, addressCountry},
 *   geo « lat, lon » (défaut : coordonnées du siège dans cities.json), phone, email,
 *   opening_hours [{day: Monday…Sunday, time: "08:00-18:00"}], price_range.
 * Ne jamais inventer : adresse, téléphone et horaires viennent du client ou de sa fiche Google.
 *
 * Clés Rank Math (titles.*, vérifiées dans includes/modules/local-seo/views/titles-options.php) :
 * knowledgegraph_type (company|person), knowledgegraph_name, local_business_type, local_address,
 * geo, phone_numbers [{type, number}], opening_hours [{day, time}], price_range, email.
 * Le nœud émis a pour @id <accueil>/#organization (repris par le provider des schémas Service).
 *
 * Retour arrière : wp option update rank-math-options-titles --format=json < <fichier de sauvegarde>
 */
$dir   = rtrim( (string) array_shift( $args ), '/' );
$apply = in_array( 'appliquer', $args, true );
$cfg   = json_decode( (string) @file_get_contents( "$dir/config.json" ), true );
$lb    = $cfg['local_business'] ?? null;
if ( ! $lb || empty( $lb['type'] ) ) {
	WP_CLI::error( "config.json > local_business (avec au moins « type ») manquant dans $dir" );
}
if ( ! class_exists( 'RankMath\Helper' ) ) {
	WP_CLI::error( 'Rank Math inactif' );
}

$opt = get_option( 'rank-math-options-titles', [] );
$new = [
	'knowledgegraph_type' => 'company',
	'local_business_type' => $lb['type'],
];
if ( ! empty( $lb['name'] ) ) {
	$new['knowledgegraph_name'] = $lb['name'];
}
if ( ! empty( $lb['address'] ) ) {
	$new['local_address'] = array_intersect_key( $lb['address'], array_flip( [ 'streetAddress', 'addressLocality', 'addressRegion', 'postalCode', 'addressCountry' ] ) );
}
$geo = $lb['geo'] ?? null;
if ( ! $geo && is_readable( "$dir/cities.json" ) ) {
	$siege = json_decode( file_get_contents( "$dir/cities.json" ), true )['siege'] ?? [];
	if ( isset( $siege['lat'], $siege['lon'] ) ) {
		$geo = $siege['lat'] . ', ' . $siege['lon'];
	}
}
if ( $geo ) {
	$new['geo'] = $geo;
}
if ( ! empty( $lb['phone'] ) ) {
	$new['phone_numbers'] = [ [ 'type' => 'customer support', 'number' => $lb['phone'] ] ];
}
if ( ! empty( $lb['opening_hours'] ) ) {
	$new['opening_hours'] = array_map( fn( $h ) => [ 'day' => $h['day'], 'time' => $h['time'] ], $lb['opening_hours'] );
}
foreach ( [ 'price_range' => 'price_range', 'email' => 'email' ] as $from => $to ) {
	if ( ! empty( $lb[ $from ] ) ) {
		$new[ $to ] = $lb[ $from ];
	}
}

if ( false !== strpos( wp_json_encode( $new, JSON_UNESCAPED_UNICODE ), '<' ) ) {
	WP_CLI::error( 'config.json > local_business contient encore des valeurs du modèle (« <…> ») : les remplacer par les vraies données du client.' );
}

$module_on = RankMath\Helper::is_module_active( 'local-seo' );
WP_CLI::log( 'Module Local SEO : ' . ( $module_on ? 'actif' : 'inactif (sera activé)' ) );
foreach ( $new as $k => $v ) {
	$before = isset( $opt[ $k ] ) ? wp_json_encode( $opt[ $k ], JSON_UNESCAPED_UNICODE ) : '(vide)';
	WP_CLI::log( sprintf( '%-20s %s  ->  %s', $k, $before, wp_json_encode( $v, JSON_UNESCAPED_UNICODE ) ) );
}
foreach ( [ 'local_address', 'phone_numbers', 'opening_hours', 'geo' ] as $k ) {
	if ( ! isset( $new[ $k ] ) ) {
		WP_CLI::warning( "$k non fourni : laissé tel quel" );
	}
}
if ( ! $apply ) {
	WP_CLI::success( 'Simulation : rien n\'a été écrit. Relancer avec « appliquer » après accord du client.' );
	return;
}

$backup = "$dir/rank-math-options-titles-" . gmdate( 'Ymd-His' ) . '.json';
if ( false === file_put_contents( $backup, wp_json_encode( $opt, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) ) ) {
	WP_CLI::error( "Sauvegarde impossible dans $backup : rien n'a été modifié" );
}
update_option( 'rank-math-options-titles', array_merge( $opt, $new ) );
if ( ! $module_on ) {
	RankMath\Helper::update_modules( [ 'local-seo' => 'on' ] );
}
WP_CLI::success( "LocalBusiness enregistré. Sauvegarde : $backup" );
WP_CLI::log( "Retour arrière : wp option update rank-math-options-titles --format=json < $backup --allow-root" );
if ( ! $module_on ) {
	WP_CLI::log( "  + module : wp eval 'RankMath\\Helper::update_modules( [ \"local-seo\" => \"off\" ] );' --allow-root" );
}
WP_CLI::log( 'Vider le cache (rocket_clean_domain) puis vérifier le nœud #organization dans le JSON-LD de l\'accueil.' );
