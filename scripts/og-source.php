<?php
/**
 * Prépare logo et photos pour l'API Vercel (qui ne lit ni WebP ni AVIF).
 *
 * Usage : wp eval-file og-source.php <url|id_attachment> [...] --allow-root
 *   Préfixer par "logo:" pour garder la transparence (sortie PNG), sinon sortie JPG.
 * Écrit dans wp-content/uploads/og-sources/ et affiche l'URL publique à utiliser.
 * Les JPG/PNG déjà compatibles sont copiés tels quels.
 */
$up   = wp_upload_dir();
$dest = $up['basedir'] . '/og-sources';
wp_mkdir_p( $dest );

foreach ( $args as $arg ) {
	$logo = 0 === strpos( $arg, 'logo:' );
	$src  = $logo ? substr( $arg, 5 ) : $arg;
	if ( ctype_digit( $src ) ) {
		$path = get_attached_file( (int) $src );
	} else {
		$rel  = strstr( (string) parse_url( $src, PHP_URL_PATH ), '/' . basename( $up['basedir'] ) . '/' );
		$path = $rel ? dirname( $up['basedir'] ) . $rel : $src;
	}
	if ( ! $path || ! file_exists( $path ) ) {
		WP_CLI::warning( "introuvable : $src" );
		continue;
	}
	$ext  = strtolower( pathinfo( $path, PATHINFO_EXTENSION ) );
	$name = pathinfo( $path, PATHINFO_FILENAME );
	$out  = $dest . '/' . $name . ( $logo ? '.png' : ( 'png' === $ext ? '.png' : '.jpg' ) );

	if ( in_array( $ext, [ 'jpg', 'jpeg', 'png' ], true ) ) {
		if ( realpath( $path ) !== realpath( $out ) ) {
			copy( $path, $out );
		}
	} else {
		$im = 'webp' === $ext ? imagecreatefromwebp( $path ) : ( function_exists( 'imagecreatefromavif' ) && 'avif' === $ext ? imagecreatefromavif( $path ) : false );
		if ( ! $im ) {
			WP_CLI::warning( "conversion impossible : $path" );
			continue;
		}
		if ( str_ends_with( $out, '.png' ) ) {
			imagealphablending( $im, false );
			imagesavealpha( $im, true );
			imagepng( $im, $out, 6 );
		} else {
			$w  = imagesx( $im );
			$h  = imagesy( $im );
			$bg = imagecreatetruecolor( $w, $h );
			imagefill( $bg, 0, 0, imagecolorallocate( $bg, 255, 255, 255 ) );
			imagecopy( $bg, $im, 0, 0, 0, 0, $w, $h );
			imagejpeg( $bg, $out, 85 );
		}
	}
	@chown( $out, fileowner( $up['basedir'] ) );
	@chgrp( $out, filegroup( $up['basedir'] ) );
	WP_CLI::log( str_replace( $up['basedir'], $up['baseurl'], $out ) . '  (' . round( filesize( $out ) / 1024 ) . ' Ko)' );
}
