// TalkFit の公開設定（アプリとLPの両方が読む）。秘密情報は絶対に書かないこと。
window.TALKFIT_CONFIG = {
  // Cloudflare Worker をデプロイした後に表示されるURL（例 'https://talkfit-api.xxxx.workers.dev'）
  // 空のままだと、アプリは「開発者向け」に入れたAPIキーで直接動く（従来動作）
  apiBase: 'https://talkfit-api.talkfit-ef9c86.workers.dev',
  // シェア画像に載せる短いURL（独自ドメインを取ったら 'talkfit.jp' など）
  shareHost: '',
  // 規約・特商法表記に載る運営者情報（公開されます）
  operatorName: 'TalkFit',
  representative: '',    // 運営責任者の氏名
  contactX: 'TalkFit2027',  // 問い合わせ先のXアカウント（@なし）
  contactEmail: '',      // 有料化する時は特商法の表記に必要
};
