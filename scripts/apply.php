<?php
/**
 * Crée ou met à jour les pages locales décrites dans <workdir>/pages.json.
 *
 * Usage : wp eval-file apply.php <workdir> [regen-images] [<slug>...] --allow-root
 *   - sans slug : toutes les pages de pages.json
 *   - regen-images : régénère l'image Vercel même si la page en a déjà une
 *
 * Pour chaque page : création (statut config.status) ou mise à jour, redirection 301 si le slug
 * change, données Elementor, méta Rank Math, schéma Service localisé, image mise en avant,
 * entrée de menu.
 */
use RankMath\Redirections\Redirection;
use RankMath\Redirections\DB as Redirection_DB;

require_once ABSPATH . 'wp-admin/includes/file.php';
require_once ABSPATH . 'wp-admin/includes/media.php';
require_once ABSPATH . 'wp-admin/includes/image.php';

wp_set_current_user( 1 );
$dir   = rtrim( (string) array_shift( $args ), '/' );
$regen = in_array( 'regen-images', $args, true );
$only  = array_values( array_diff( $args, [ 'regen-images' ] ) );
$cfg   = json_decode( file_get_contents( "$dir/config.json" ), true );
$pages = json_decode( file_get_contents( "$dir/pages.json" ), true );
if ( ! $cfg || ! $pages ) {
	WP_CLI::error( "config.json ou pages.json illisible dans $dir" );
}
$status = $cfg['status'] ?? 'draft';
$brand  = $cfg['brand'] ?? get_bloginfo( 'name' );

function seo_local_image( $id, $p, $cfg, $brand, $replace ) {
	$og  = $cfg['og'];
	$url = add_query_arg( array_map( 'rawurlencode', [
		'website'    => '_',
		'color'      => ltrim( $og['color'], '#' ),
		'buttonText' => $og['button'] ?? 'Cliquez pour en savoir plus',
		'logoURL'    => $og['logo'],
		'imageURL'   => $p['og_image'],
		'postTitle'  => $p['og_post_title'],
		'title'      => $p['og_title'],
	] ), $og['template'] ?? 'https://vercel-og-nextjs-git-main-gianinavette.vercel.app/api/style3' );

	$tmp = download_url( $url, 90 );
	if ( is_wp_error( $tmp ) ) {
		WP_CLI::warning( "{$p['slug']} : image non générée ({$tmp->get_error_message()})" );
		return;
	}
	if ( filesize( $tmp ) < 50000 ) {
		@unlink( $tmp );
		WP_CLI::warning( "{$p['slug']} : image Vercel suspecte (< 50 Ko) : logo ou photo illisible (WebP ?)" );
		return;
	}
	$old    = get_post_thumbnail_id( $id );
	$att_id = media_handle_sideload( [ 'name' => $p['slug'] . '.png', 'tmp_name' => $tmp ], $id, $p['title'] );
	if ( is_wp_error( $att_id ) ) {
		@unlink( $tmp );
		WP_CLI::warning( "{$p['slug']} : import image échoué ({$att_id->get_error_message()})" );
		return;
	}
	update_post_meta( $att_id, '_wp_attachment_image_alt', "{$p['title']} - {$brand}" );
	set_post_thumbnail( $id, $att_id );
	update_post_meta( $id, 'rank_math_facebook_image', wp_get_attachment_url( $att_id ) );
	update_post_meta( $id, 'rank_math_facebook_image_id', $att_id );
	update_post_meta( $id, 'rank_math_twitter_use_facebook', 'on' );
	if ( $replace && $old && (int) $old !== (int) $att_id ) {
		wp_delete_attachment( $old, true );
	}
}

/**
 * @id du nœud Organization / LocalBusiness / Person réellement émis par Rank Math : lu, jamais supposé.
 * 1. config.json > provider_id (relevé dans le JSON-LD du site, dans le navigateur) ;
 * 2. sinon le JSON-LD de la page d'accueil : publisher du nœud WebSite, ou nœud #organization / #person ;
 * 3. sinon null : le Service est écrit sans provider, avec un avertissement.
 */
function seo_local_provider_id( $cfg ) {
	static $found = false;
	if ( false !== $found ) {
		return $found;
	}
	$found = null;
	if ( ! empty( $cfg['provider_id'] ) ) {
		return $found = $cfg['provider_id'];
	}
	$res = wp_remote_get( home_url( '/' ), [ 'timeout' => 20 ] );
	if ( ! is_wp_error( $res ) && preg_match_all( '#<script[^>]*class="rank-math-schema[^"]*"[^>]*>(.*?)</script>#s', wp_remote_retrieve_body( $res ), $m ) ) {
		foreach ( $m[1] as $json ) {
			$data  = json_decode( $json, true );
			$graph = $data['@graph'] ?? ( $data ? [ $data ] : [] );
			foreach ( $graph as $node ) {
				if ( in_array( 'WebSite', (array) ( $node['@type'] ?? [] ), true ) && ! empty( $node['publisher']['@id'] ) ) {
					return $found = $node['publisher']['@id'];
				}
			}
			foreach ( $graph as $node ) {
				if ( ! empty( $node['@id'] ) && preg_match( '/#(organization|person)$/', $node['@id'] ) ) {
					return $found = $node['@id'];
				}
			}
		}
	}
	WP_CLI::warning( "Nœud Organization/LocalBusiness de Rank Math introuvable sur la page d'accueil (serveur qui ne se joint pas lui-même ?) : schéma Service sans provider. Relever son @id dans le JSON-LD (navigateur) et l'indiquer dans config.json > provider_id." );
	return $found;
}

/**
 * Schéma Service propre à la page, au format Rank Math (rank_math_schema_Service) : prestation
 * localisée, zone desservie (ville + coordonnées + département, communes du bloc local),
 * sous-prestations réelles. Pas de prix ni de disponibilité (ce serait inventé). Les autres
 * schémas de la page (Article…) sont supprimés.
 * config.json > schema_mode = "source" : ancien comportement (copie du schéma de la page source).
 */
function seo_local_schema( $id, $p, $cfg ) {
	if ( 'source' === ( $cfg['schema_mode'] ?? '' ) ) {
		seo_local_schema_source( $id, $p );
		return;
	}
	foreach ( array_keys( get_post_meta( $id ) ) as $k ) {
		if ( 0 === strpos( $k, 'rank_math_schema_' ) && 'rank_math_schema_Service' !== $k ) {
			delete_post_meta( $id, $k );
		}
	}
	$service = $p['service_name'] ?? $p['og_post_title'];
	$city    = $p['city'] ?? $p['og_title'];
	$label   = trim( $service . ' ' . ( $p['loc'] ?? "à $city" ) );

	if ( 'departement' === ( $p['zone_type'] ?? 'ville' ) ) {
		$main = [ '@type' => 'AdministrativeArea', 'name' => $city ];
	} else {
		$main = [ '@type' => 'City', 'name' => $city ];
		if ( isset( $p['lat'], $p['lon'] ) ) {
			$main['geo'] = [ '@type' => 'GeoCoordinates', 'latitude' => $p['lat'], 'longitude' => $p['lon'] ];
		}
		if ( ! empty( $p['dept_name'] ) ) {
			$main['containedInPlace'] = [ '@type' => 'AdministrativeArea', 'name' => $p['dept_name'] ];
		}
	}
	$area = [ $main ];
	foreach ( $p['area'] ?? [] as $name ) {
		$area[] = [ '@type' => 'City', 'name' => $name ];
	}

	$schema = [
		'metadata'    => [ 'type' => 'template', 'isPrimary' => '1', 'title' => 'Service', 'reviewLocationShortcode' => '[rank_math_rich_snippet]' ],
		'@type'       => 'Service',
		'name'        => $label,
		'serviceType' => $service,
		'description' => '%seo_description%',
		// Pages créées à la racine : l'URL se déduit du slug, y compris pour un brouillon publié plus tard.
		'url'         => 'publish' === get_post_status( $id ) ? get_permalink( $id ) : home_url( user_trailingslashit( $p['slug'] ) ),
	];
	$provider = seo_local_provider_id( $cfg );
	if ( $provider ) {
		$schema['provider'] = [ '@id' => $provider ];
	}
	$schema['areaServed'] = $area;
	if ( ! empty( $p['offers'] ) ) {
		$schema['hasOfferCatalog'] = [
			'@type'           => 'OfferCatalog',
			'name'            => $label,
			'itemListElement' => array_map( fn( $o ) => [ '@type' => 'Offer', 'itemOffered' => [ '@type' => 'Service', 'name' => $o ] ], $p['offers'] ),
		];
	}
	// Objet ImageObject et non chaîne : Rank Math supprime une propriété image de type chaîne.
	$schema['image'] = [ '@type' => 'ImageObject', 'url' => '%post_thumbnail%' ];

	$current                         = get_post_meta( $id, 'rank_math_schema_Service', true );
	$schema['metadata']['shortcode'] = $current['metadata']['shortcode'] ?? 's-' . wp_generate_uuid4();
	update_post_meta( $id, 'rank_math_schema_Service', $schema );
	update_post_meta( $id, 'rank_math_rich_snippet', 'off' );
}

function seo_local_schema_source( $id, $p ) {
	$type = $p['schema'] ?: 'Service';
	foreach ( array_keys( get_post_meta( $id ) ) as $k ) {
		if ( 0 === strpos( $k, 'rank_math_schema_' ) && "rank_math_schema_$type" !== $k ) {
			delete_post_meta( $id, $k );
		}
	}
	$schema = get_post_meta( $p['source_id'], "rank_math_schema_$type", true );
	if ( ! is_array( $schema ) ) {
		$schema = [
			'metadata'    => [ 'type' => 'template', 'isPrimary' => '1', 'title' => $type, 'reviewLocationShortcode' => '[rank_math_rich_snippet]' ],
			'@type'       => $type,
			'name'        => '%seo_title%',
			'description' => '%seo_description%',
			'offers'      => [ '@type' => 'Offer', 'availability' => 'InStock' ],
			'image'       => [ '@type' => 'ImageObject', 'url' => '%post_thumbnail%' ],
		];
	}
	$current                         = get_post_meta( $id, "rank_math_schema_$type", true );
	$schema['metadata']['shortcode'] = $current['metadata']['shortcode'] ?? 's-' . wp_generate_uuid4();
	update_post_meta( $id, "rank_math_schema_$type", $schema );
	update_post_meta( $id, 'rank_math_rich_snippet', 'off' );
}

foreach ( $pages as $p ) {
	if ( $only && ! in_array( $p['slug'], $only, true ) ) {
		continue;
	}
	$page = get_page_by_path( $p['slug'], OBJECT, 'page' );
	if ( ! $page && ! empty( $p['old_slug'] ) ) {
		$page = get_page_by_path( $p['old_slug'], OBJECT, 'page' );
	}
	$created = false;

	if ( ! $page ) {
		$id = wp_insert_post( [
			'post_type'   => 'page',
			'post_status' => $status,
			'post_author' => 1,
			'post_title'  => $p['title'],
			'post_name'   => $p['slug'],
		], true );
		if ( is_wp_error( $id ) ) {
			WP_CLI::warning( "{$p['slug']} : " . $id->get_error_message() );
			continue;
		}
		foreach ( [ '_elementor_edit_mode', '_elementor_template_type', '_elementor_version', '_elementor_pro_version', '_wp_page_template' ] as $k ) {
			update_post_meta( $id, $k, get_post_meta( $p['source_id'], $k, true ) );
		}
		$created = true;
	} else {
		$id = $page->ID;
		if ( $page->post_name !== $p['slug'] ) {
			$old     = $page->post_name;
			$old_url = get_permalink( $id );
			// Une redirection existante depuis le nouveau slug créerait une boucle : on la supprime.
			for ( $n = 0; $n < 5 && ( $loop = Redirection_DB::match_redirections( $p['slug'] ) ) && ! empty( $loop['id'] ); $n++ ) {
				Redirection_DB::delete( [ $loop['id'] ] );
				WP_CLI::log( "  redirection #{$loop['id']} supprimée (source /{$p['slug']}/)" );
			}
			wp_update_post( [ 'ID' => $id, 'post_name' => $p['slug'] ] );
			global $wpdb;
			$chained = $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->prefix}rank_math_redirections SET url_to = %s WHERE url_to = %s", get_permalink( $id ), $old_url ) );
			if ( $chained ) {
				WP_CLI::log( "  $chained redirection(s) en chaîne repointée(s) vers " . get_permalink( $id ) );
			}
			if ( 'publish' === $page->post_status && ! Redirection_DB::match_redirections( $old ) ) {
				Redirection::from( [
					'sources'     => [ [ 'pattern' => $old, 'comparison' => 'exact' ] ],
					'url_to'      => get_permalink( $id ),
					'header_code' => 301,
					'status'      => 'active',
				] )->save();
				WP_CLI::log( "  301 /{$old}/ -> " . get_permalink( $id ) );
			}
		}
		if ( $page->post_title !== $p['title'] ) {
			wp_update_post( [ 'ID' => $id, 'post_title' => $p['title'] ] );
		}
	}

	\Elementor\Plugin::$instance->documents->get( $id, false )
		->save( [ 'elements' => json_decode( $p['elementor_data'], true ) ] );

	update_post_meta( $id, 'rank_math_title', $p['rm_title'] );
	update_post_meta( $id, 'rank_math_description', $p['rm_desc'] );
	update_post_meta( $id, 'rank_math_focus_keyword', $p['rm_focus'] );
	seo_local_schema( $id, $p, $cfg );

	if ( $created || $regen || ! has_post_thumbnail( $id ) ) {
		seo_local_image( $id, $p, $cfg, $brand, ! $created );
	}

	if ( ! empty( $cfg['menu_id'] ) && ! empty( $p['menu_parent'] ) ) {
		$in_menu = array_filter( (array) wp_get_nav_menu_items( $cfg['menu_id'] ), fn( $it ) => (int) $it->object_id === (int) $id );
		if ( ! $in_menu ) {
			wp_update_nav_menu_item( $cfg['menu_id'], 0, [
				'menu-item-object-id' => $id,
				'menu-item-object'    => 'page',
				'menu-item-type'      => 'post_type',
				'menu-item-parent-id' => $p['menu_parent'],
				'menu-item-status'    => 'publish',
			] );
		}
	}

	WP_CLI::success( ( $created ? 'créée ' : 'mise à jour ' ) . "{$id} {$p['slug']} (" . get_post_status( $id ) . ')' );
}
