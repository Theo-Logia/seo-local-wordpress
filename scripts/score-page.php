<?php
/**
 * Génère une page HTML temporaire qui exécute l'analyseur JS officiel de Rank Math (le même que
 * l'éditeur) sur les pages données, puis expose window.rmScores = {id: {score, failed[]}}.
 *
 * Usage : wp eval-file score-page.php <ABSPATH>/rm-score-<aléatoire>.html <workdir|id> [<id>...] --allow-root
 *   <workdir> : prend toutes les pages de <workdir>/pages.json
 * Le fichier doit être dans la racine web et avoir un NOUVEAU nom à chaque passage (cache navigateur).
 * Le supprimer après lecture : rm -f <ABSPATH>/rm-score-*.html
 */
use RankMath\Helper;
use RankMath\Paper\Paper;

$out = array_shift( $args );
$ids = [];
foreach ( $args as $a ) {
	if ( is_dir( $a ) ) {
		foreach ( json_decode( file_get_contents( rtrim( $a, '/' ) . '/pages.json' ), true ) as $p ) {
			$pg = get_page_by_path( $p['slug'], OBJECT, 'page' );
			if ( $pg ) {
				$ids[] = $pg->ID;
			}
		}
	} else {
		$ids[] = (int) $a;
	}
}
wp_set_current_user( 1 );

$tool = \RankMath\Tools\Update_Score::get();
global $post;
$post = get_post( $ids[0] );
setup_postdata( $post );
$tool->screen->localize();

$ref  = new ReflectionProperty( rank_math()->json, 'data' );
$ref->setAccessible( true );
$json = $ref->getValue( rank_math()->json );
$rm   = apply_filters( 'rank_math/json_data', $json['rankMath'] ?? [] );

rank_math()->variables->setup();
$data = [];
foreach ( $ids as $id ) {
	$p        = get_post( $id );
	$keywords = array_map( 'trim', explode( ',', Helper::get_post_meta( 'focus_keyword', $id ) ) );
	$v        = [
		'title'        => Helper::replace_vars( '%seo_title%', $p ),
		'description'  => Helper::replace_vars( '%seo_description%', $p ),
		'keywords'     => $keywords,
		'keyword'      => $keywords[0],
		'content'      => strtr(
			preg_replace( '#<(script|style)[^>]*>.*?</\1>#si', '', \Elementor\Plugin::$instance->frontend->get_builder_content( $id, true ) ),
			[ '&rsquo;' => '’', '&lsquo;' => '‘', '&#8217;' => '’', '&#8216;' => '‘', '&#039;' => "'", '&rdquo;' => '”', '&ldquo;' => '“', '&hellip;' => '…', '&ndash;' => '–', '&nbsp;' => ' ' ]
		),
		'url'          => urldecode( get_permalink( $id ) ?: home_url( '/' . $p->post_name . '/' ) ),
		'hasContentAi' => ! empty( Helper::get_post_meta( 'contentai_score', $id ) ),
		'post_type'    => $p->post_type,
	];
	if ( 'draft' === $p->post_status ) {
		$v['url'] = home_url( '/' . $p->post_name . '/' );
	}
	if ( has_post_thumbnail( $id ) ) {
		$v['thumbnail']    = get_the_post_thumbnail_url( $id );
		$v['thumbnailAlt'] = get_post_meta( get_post_thumbnail_id( $id ), '_wp_attachment_image_alt', true );
	}
	$data[ $id ] = $v;
}

$inc  = wp_make_link_relative( includes_url( 'js/dist/' ) );
$libs = [ 'vendor/lodash.min.js', 'hooks.min.js', 'i18n.min.js', 'autop.min.js', 'url.min.js', 'wordcount.min.js', 'dom-ready.min.js' ];
$html = "<!doctype html><meta charset=utf-8><title>rm</title>\n<script src='" . wp_make_link_relative( includes_url( 'js/jquery/jquery.min.js' ) ) . "'></script>\n";
foreach ( $libs as $l ) {
	$html .= "<script src='{$inc}{$l}'></script>\n";
}
$html .= '<script>window.lodash = _.noConflict(); var rankMath = ' . wp_json_encode( $rm ) . ";\nrankMath.links = rankMath.links || {};\nvar rmData = " . wp_json_encode( $data ) . ";</script>\n";
$html .= "<script src='" . wp_make_link_relative( rank_math()->plugin_url() ) . "assets/admin/js/analyzer.js'></script>\n";
$html .= <<<'JS'
<script>
window.rmScores = null;
(async function () {
  try {
    const A = window.rankMathAnalyzer, o = window.lodash;
    const dia = {};
    o.forEach(rankMath.assessor.diacritics, (e, t) => { dia[t] = new RegExp(e, 'g'); });
    const f = (s) => { if (s === undefined) return s; for (const t in dia) s = s.replace(dia[t], t); return s; };
    const tests = o.difference(rankMath.assessor.researchesTests, ['keywordNotUsed']);
    const res = {};
    for (const [id, e] of Object.entries(rmData)) {
      const rm = new A.ResultManager(), p = new A.Paper();
      p.setTitle(e.title); p.setDescription(e.description); p.setText(e.content);
      p.setKeyword(e.keyword); p.setKeywords(e.keywords); p.setPermalink(e.url); p.setUrl(e.url);
      p.setSchema(e.schemas); p.setPostType(e.post_type);
      if (e.thumbnail) p.setThumbnail(e.thumbnail);
      if (e.thumbnailAlt) p.setThumbnailAltText(f(e.thumbnailAlt));
      p.setContentAI(e.hasContentAi);
      const r = await new A.Analyzer({ i18n: wp.i18n, analysis: tests }).analyzeSome(tests, p);
      rm.update(p.getKeyword(), r, true);
      const failed = Object.entries(r).filter(([k, v]) => !v.hasScore || !v.hasScore()).map(([k]) => k);
      res[id] = { score: rm.getScore(p.getKeyword()), failed };
    }
    window.rmScores = res;
  } catch (err) { window.rmScores = { error: String(err && err.stack || err) }; }
})();
</script>
JS;
file_put_contents( $out, $html );
WP_CLI::success( $out . ' (' . count( $ids ) . ' pages : ' . implode( ' ', $ids ) . ')' );
