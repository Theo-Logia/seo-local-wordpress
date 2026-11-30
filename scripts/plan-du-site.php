<?php
/**
 * Ajoute toutes les pages de pages.json dans une catégorie dédiée de la page Plan du site (Elementor).
 *
 * Usage : wp eval-file plan-du-site.php <workdir> --allow-root
 * config.json > plan : { "page_id": 230, "section_title": "Zones d'intervention", "clone_after": "Nos prestations" }
 *
 * - Si un titre « section_title » existe : sa liste d'icônes est réécrite (24 pages = 24 liens).
 * - Sinon : le bloc qui contient le titre « clone_after » et sa liste est dupliqué juste après,
 *   renommé, et rempli. Les liens sont dynamiques (balise internal-url), donc suivent les changements de slug.
 * Sauvegarde préalable : <workdir>/backup-plan-<id>-<date>.json
 */
wp_set_current_user( 1 );
$dir   = rtrim( (string) array_shift( $args ), '/' );
$cfg   = json_decode( file_get_contents( "$dir/config.json" ), true );
$pages = json_decode( file_get_contents( "$dir/pages.json" ), true );
$plan  = $cfg['plan'] ?? null;
if ( ! $plan ) {
	WP_CLI::error( 'config.json : bloc "plan" manquant' );
}
$pid = (int) $plan['page_id'];
$raw = get_post_meta( $pid, '_elementor_data', true );
if ( ! $raw ) {
	WP_CLI::error( "La page $pid n'est pas construite avec Elementor : ajouter les liens à la main ou adapter le script." );
}
file_put_contents( "$dir/backup-plan-$pid-" . gmdate( 'Ymd-His' ) . '.json', $raw );
$data = json_decode( $raw, true );

$order = array_keys( $cfg['services'] );
usort( $pages, fn( $a, $b ) => array_search( $a['service'], $order, true ) <=> array_search( $b['service'], $order, true ) );

$norm = fn( $s ) => trim( mb_strtolower( wp_strip_all_tags( html_entity_decode( (string) $s ) ) ) );

// Les éléments sont repérés par leur chemin d'index : $data[p0]['elements'][p1]...
function seo_find_path( array $els, callable $match, array $prefix = [] ) {
	foreach ( $els as $i => $e ) {
		if ( $match( $e ) ) {
			return array_merge( $prefix, [ $i ] );
		}
		if ( ! empty( $e['elements'] ) ) {
			$r = seo_find_path( $e['elements'], $match, array_merge( $prefix, [ $i ] ) );
			if ( null !== $r ) {
				return $r;
			}
		}
	}
	return null;
}

function &seo_node( array &$els, array $path ) {
	$n = &$els[ $path[0] ];
	foreach ( array_slice( $path, 1 ) as $i ) {
		$n = &$n['elements'][ $i ];
	}
	return $n;
}

$is_heading = fn( $title ) => fn( $e ) => 'heading' === ( $e['widgetType'] ?? '' ) && $norm( $e['settings']['title'] ?? '' ) === $norm( $title );
$is_list    = fn( $e ) => 'icon-list' === ( $e['widgetType'] ?? '' );

// Bloc = ancêtre le plus proche du titre qui contient aussi une liste d'icônes.
$block_path = function ( array $data, string $title ) use ( $is_heading, $is_list ) {
	$h = seo_find_path( $data, $is_heading( $title ) );
	if ( null === $h ) {
		return null;
	}
	for ( $len = count( $h ) - 1; $len >= 1; $len-- ) {
		$cand = array_slice( $h, 0, $len );
		$node = seo_node( $data, $cand );
		if ( null !== seo_find_path( $node['elements'] ?? [], $is_list ) ) {
			return $cand;
		}
	}
	return null;
};

function seo_new_ids( array &$el ) {
	$el['id'] = substr( md5( wp_generate_uuid4() ), 0, 7 );
	foreach ( $el['elements'] ?? [] as $i => $c ) {
		seo_new_ids( $el['elements'][ $i ] );
	}
}

$path = $block_path( $data, $plan['section_title'] );
if ( $path ) {
	WP_CLI::log( "Catégorie « {$plan['section_title']} » trouvée : mise à jour" );
} else {
	$src = $block_path( $data, $plan['clone_after'] );
	if ( ! $src ) {
		WP_CLI::error( "Titre « {$plan['clone_after']} » introuvable (ou sans liste d'icônes) sur la page $pid" );
	}
	$copy = seo_node( $data, $src );
	seo_new_ids( $copy );
	$hp                       = seo_find_path( $copy['elements'], $is_heading( $plan['clone_after'] ) );
	$h                        = &seo_node( $copy['elements'], $hp );
	$h['settings']['title']   = $plan['section_title'];
	unset( $h );
	$idx = end( $src );
	if ( 1 === count( $src ) ) {
		array_splice( $data, $idx + 1, 0, [ $copy ] );
	} else {
		$parent = &seo_node( $data, array_slice( $src, 0, -1 ) );
		array_splice( $parent['elements'], $idx + 1, 0, [ $copy ] );
		unset( $parent );
	}
	$path              = $src;
	$path[ count( $path ) - 1 ] = $idx + 1;
	WP_CLI::log( "Catégorie « {$plan['section_title']} » créée après « {$plan['clone_after']} »" );
}

$block = &seo_node( $data, $path );
$list  = &seo_node( $block['elements'], seo_find_path( $block['elements'], $is_list ) );
$tpl   = $list['settings']['icon_list'][0] ?? [];
$items = [];
foreach ( $pages as $p ) {
	$pg = get_page_by_path( $p['slug'], OBJECT, 'page' );
	if ( ! $pg || 'publish' !== $pg->post_status ) {
		WP_CLI::warning( "{$p['slug']} non publiée : ignorée" );
		continue;
	}
	$it         = $tpl;
	$it['text'] = $p['title'];
	$it['_id']  = substr( md5( $p['slug'] ), 0, 7 );
	$it['link'] = [ 'url' => get_permalink( $pg ), 'is_external' => '', 'nofollow' => '' ];
	$it['__dynamic__'] = [
		'link' => '[elementor-tag id="' . substr( md5( 'l' . $p['slug'] ), 0, 7 ) . '" name="internal-url" settings="' . rawurlencode( wp_json_encode( [ 'type' => 'post', 'post_id' => (string) $pg->ID ] ) ) . '"]',
	];
	$items[] = $it;
}
$list['settings']['icon_list'] = $items;
unset( $list, $block );

\Elementor\Plugin::$instance->documents->get( $pid, false )->save( [ 'elements' => $data ] );
WP_CLI::success( count( $items ) . " liens dans « {$plan['section_title']} » (page $pid)" );
