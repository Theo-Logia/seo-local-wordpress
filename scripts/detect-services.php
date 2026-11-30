<?php
/**
 * Repère les pages prestations du site et les pages locales déjà en ligne.
 *
 * Usage : wp eval-file detect-services.php <workdir> --allow-root
 * Écrit <workdir>/services.json :
 *   services    : pages candidates { key, id, title, slug, url, parent, h1, keyword, variants,
 *                 signals, keep }. keep = true si la page est construite avec Elementor et rangée
 *                 sous un menu ou une page parente « Prestations / Services… ». À faire
 *                 confirmer avant la suite.
 *   local_pages : pages qui ressemblent déjà à des pages locales (« … à Crest », « … en Drôme »),
 *                 pour ne pas les recréer.
 *   ignored     : pages écartées et raison.
 * Si services.json existe déjà, il est conservé dans services.json.bak.
 */
$dir = rtrim( (string) array_shift( $args ), '/' );
if ( '' === $dir ) {
	WP_CLI::error( 'Usage : wp eval-file detect-services.php <workdir> --allow-root' );
}
wp_mkdir_p( $dir );

$hub     = '/prestation|service|savoir|activit|expertise|metier|métier|solution|^nos |^notre /iu';
$exclude = '/accueil|home|contact|mention|legal|légal|confidential|cgv|cgu|condition|plan-du-site|plan du site|sitemap|blog|actualit|a-propos|à propos|qui-sommes|qui sommes|equipe|équipe|avis|temoignage|témoignage|realisation|réalisation|devis|merci|panier|commande|compte|cookie|recrut|emploi/iu';
$is_local = fn( $title ) => (bool) preg_match( '/\s(à|au|aux|en|sur|dans le|dans la)\s+\p{Lu}/u', $title );

$front = (int) get_option( 'page_on_front' );
$blog  = (int) get_option( 'page_for_posts' );

// Pages rangées sous une entrée de menu « Prestations », « Nos services »…
$in_menu = [];
foreach ( wp_get_nav_menus() as $menu ) {
	$items = wp_get_nav_menu_items( $menu->term_id ) ?: [];
	$hubs  = [];
	foreach ( $items as $it ) {
		if ( preg_match( $hub, $it->title ) ) {
			$hubs[ $it->ID ] = true;
		}
	}
	foreach ( $items as $it ) {
		if ( 'page' === $it->object && isset( $hubs[ (int) $it->menu_item_parent ] ) ) {
			$in_menu[ (int) $it->object_id ] = $menu->name;
		}
	}
}

$h1 = function ( $id ) {
	$data = json_decode( (string) get_post_meta( $id, '_elementor_data', true ), true );
	if ( ! $data ) {
		return '';
	}
	$found = '';
	$walk  = function ( $els ) use ( &$walk, &$found ) {
		foreach ( $els as $e ) {
			if ( $found ) {
				return;
			}
			$s = $e['settings'] ?? [];
			if ( 'heading' === ( $e['widgetType'] ?? '' ) && 'h1' === ( $s['header_size'] ?? '' ) && ! empty( $s['title'] ) ) {
				$found = trim( preg_replace( '/\s+/', ' ', wp_strip_all_tags( $s['title'] ) ) );
				return;
			}
			$walk( $e['elements'] ?? [] );
		}
	};
	$walk( $data );
	return $found;
};

$out   = [ 'site' => home_url( '/' ), 'services' => [], 'local_pages' => [], 'ignored' => [] ];
$pages = get_posts( [ 'post_type' => 'page', 'post_status' => 'publish', 'numberposts' => -1, 'orderby' => 'menu_order title', 'order' => 'ASC' ] );
foreach ( $pages as $p ) {
	$title = html_entity_decode( get_the_title( $p ), ENT_QUOTES );
	if ( in_array( $p->ID, [ $front, $blog ], true ) ) {
		$out['ignored'][] = [ 'id' => $p->ID, 'title' => $title, 'reason' => 'accueil / blog' ];
		continue;
	}
	if ( preg_match( $exclude, $title ) || preg_match( $exclude, $p->post_name ) ) {
		$out['ignored'][] = [ 'id' => $p->ID, 'title' => $title, 'reason' => 'page institutionnelle' ];
		continue;
	}
	if ( $is_local( $title ) ) {
		$out['local_pages'][] = [ 'id' => $p->ID, 'title' => $title, 'slug' => $p->post_name ];
		continue;
	}
	$parent  = $p->post_parent ? html_entity_decode( get_the_title( $p->post_parent ), ENT_QUOTES ) : '';
	$signals = [];
	if ( isset( $in_menu[ $p->ID ] ) ) {
		$signals[] = 'menu:' . $in_menu[ $p->ID ];
	}
	if ( $parent && preg_match( $hub, $parent ) ) {
		$signals[] = 'parent:' . $parent;
	}
	$elementor = (bool) get_post_meta( $p->ID, '_elementor_data', true );
	if ( $elementor ) {
		$signals[] = 'elementor';
	}
	if ( ! $signals ) {
		$out['ignored'][] = [ 'id' => $p->ID, 'title' => $title, 'reason' => 'ni menu prestations, ni Elementor' ];
		continue;
	}
	$keyword = mb_strtolower( preg_replace( '/^(nos|notre|nôtre)\s+/iu', '', $title ) );
	$out['services'][] = [
		'key'      => sanitize_title( $keyword ),
		'id'       => $p->ID,
		'title'    => $title,
		'slug'     => $p->post_name,
		'url'      => get_permalink( $p ),
		'parent'   => $parent,
		'h1'       => $h1( $p->ID ),
		'keyword'  => $keyword,
		'variants' => [],
		'signals'  => $signals,
		// Sans Elementor, la page ne peut pas servir de source à build.py / apply.php.
		'keep'     => $elementor && count( $signals ) > 1,
	];
}

if ( file_exists( "$dir/services.json" ) ) {
	copy( "$dir/services.json", "$dir/services.json.bak" );
}
file_put_contents( "$dir/services.json", wp_json_encode( $out, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) );

WP_CLI::log( "\nPrestations candidates (keep = proposée par défaut) :" );
WP_CLI\Utils\format_items( 'table', array_map( fn( $s ) => [
	'keep'    => $s['keep'] ? 'oui' : 'non',
	'id'      => $s['id'],
	'titre'   => $s['title'],
	'mot-clé' => $s['keyword'],
	'signaux' => implode( ', ', $s['signals'] ),
], $out['services'] ), [ 'keep', 'id', 'titre', 'mot-clé', 'signaux' ] );
if ( $out['local_pages'] ) {
	WP_CLI::log( "\nPages locales déjà en ligne (exclues du classement) :" );
	WP_CLI\Utils\format_items( 'table', $out['local_pages'], [ 'id', 'title', 'slug' ] );
}
WP_CLI::success( count( $out['services'] ) . ' prestations candidates, ' . count( $out['local_pages'] ) . " pages locales, " . count( $out['ignored'] ) . " ignorées -> $dir/services.json" );
