<?php
/**
 * Exporte les pages prestations sources pour préparer content.py.
 *
 * Usage : wp eval-file export-source.php <workdir> <page_id> [<page_id>...] --allow-root
 * Écrit <workdir>/src-<id>.json (données Elementor) et <workdir>/texts-<id>.txt :
 *   chaque ligne = profondeur | id | widget | réglage | texte (balises retirées)
 * Les méta Rank Math et le schéma de la source sont affichés en fin de fichier texte.
 */
$dir = rtrim( (string) array_shift( $args ), '/' );
wp_mkdir_p( $dir );

foreach ( array_map( 'intval', $args ) as $id ) {
	$raw = get_post_meta( $id, '_elementor_data', true );
	if ( ! $raw ) {
		WP_CLI::warning( "$id : pas de données Elementor" );
		continue;
	}
	$data = json_decode( $raw, true );
	file_put_contents( "$dir/src-$id.json", wp_json_encode( $data, JSON_UNESCAPED_UNICODE ) );

	$lines = [];
	$walk  = function ( $els, $depth ) use ( &$walk, &$lines ) {
		foreach ( $els as $e ) {
			$type = $e['widgetType'] ?? $e['elType'];
			foreach ( $e['settings'] ?? [] as $k => $v ) {
				if ( '_' === $k[0] || false !== strpos( $k, 'css' ) ) {
					continue;
				}
				if ( is_string( $v ) && '' !== trim( wp_strip_all_tags( $v ) ) && ! preg_match( '/^(#|\d|https?:|[a-z_-]+$)/i', trim( $v ) ) ) {
					$lines[] = str_repeat( '  ', $depth ) . "{$e['id']} | $type | $k | " . trim( preg_replace( '/\s+/', ' ', wp_strip_all_tags( $v ) ) );
				} elseif ( is_array( $v ) && isset( $v[0] ) && is_array( $v[0] ) ) {
					foreach ( $v as $i => $item ) {
						foreach ( [ 'text', 'item_title', 'tab_title', 'tab_content', 'title', 'description' ] as $sub ) {
							if ( ! empty( $item[ $sub ] ) && is_string( $item[ $sub ] ) ) {
								$lines[] = str_repeat( '  ', $depth ) . "{$e['id']} | $type | {$k}[$i].$sub | " . trim( preg_replace( '/\s+/', ' ', wp_strip_all_tags( $item[ $sub ] ) ) );
							}
						}
					}
				}
			}
			if ( ! empty( $e['__dynamic__'] ) ) {
				$lines[] = str_repeat( '  ', $depth ) . "{$e['id']} | $type | __dynamic__ | " . wp_json_encode( $e['__dynamic__'], JSON_UNESCAPED_UNICODE );
			}
			if ( ! empty( $e['elements'] ) ) {
				$lines[] = str_repeat( '  ', $depth ) . "[{$e['id']} $type]";
				$walk( $e['elements'], $depth + 1 );
			}
		}
	};
	$walk( $data, 0 );

	$lines[] = "\n--- Rank Math ---";
	foreach ( get_post_meta( $id ) as $k => $v ) {
		if ( 0 === strpos( $k, 'rank_math_' ) ) {
			$lines[] = "$k = " . mb_substr( $v[0], 0, 400 );
		}
	}
	$lines[] = 'slug = ' . get_post_field( 'post_name', $id ) . ' | titre = ' . get_the_title( $id ) . ' | parent = ' . wp_get_post_parent_id( $id );
	file_put_contents( "$dir/texts-$id.txt", implode( "\n", $lines ) . "\n" );
	WP_CLI::success( "$id -> $dir/src-$id.json, texts-$id.txt (" . count( $lines ) . ' lignes)' );
}
