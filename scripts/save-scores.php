<?php
/**
 * Enregistre les scores Rank Math calculés par score-page.php (colonne SEO de la liste Pages).
 *
 * Usage : wp eval-file save-scores.php '<json window.rmScores>' --allow-root
 *     ou : wp eval-file save-scores.php 8376:90 8380:89 ... --allow-root
 */
$scores = [];
$json   = json_decode( implode( ' ', $args ), true );
if ( is_array( $json ) ) {
	foreach ( $json as $id => $r ) {
		$scores[ (int) $id ] = (int) ( is_array( $r ) ? ( $r['score'] ?? $r[0] ) : $r );
	}
} else {
	foreach ( $args as $a ) {
		[ $id, $s ] = array_map( 'intval', explode( ':', $a ) );
		$scores[ $id ] = $s;
	}
}
foreach ( $scores as $id => $s ) {
	if ( ! get_post( $id ) || $s <= 0 ) {
		WP_CLI::warning( "$id ignoré" );
		continue;
	}
	update_post_meta( $id, 'rank_math_seo_score', $s );
	WP_CLI::log( "$id " . get_post_field( 'post_name', $id ) . " = $s" );
}
WP_CLI::success( count( $scores ) . ' scores enregistrés' );
