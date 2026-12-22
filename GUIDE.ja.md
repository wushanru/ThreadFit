# ThreadFit · 使い方

[ThreadFit](README.ja.md) · [简体中文](GUIDE.md) · [English](GUIDE.en.md)

**[布を切る・引く](https://threadfit-emi.pages.dev/cut?lang=ja)**　·　**[走行と風](https://threadfit-emi.pages.dev/run?lang=ja)**　·　[実験室を開く](https://threadfit-emi.pages.dev/?lang=ja)

ブラウザーで布を切るか、重ね着した衣装を走らせ、旋回や急停止を試せます。接触、相対風、慣性の違いを観察できます。インストール不要。走行デモの初回読み込みは約 173 MB です。デスクトップ環境を推奨します。

**[衣装の実装手順](examples/ac03/README.ja.md)** · [Codex](AGENTS.md) · [C++](ThreadFit/runtime/src/ThreadFit.h) · [WASM](examples/ac03/driver.cjs)

Shift と WASD で走り、スペースキーで急停止します。「複数の風」を選び、レイヤーでスカート、上着、帯の動きを見比べます。「体」で頭部のないトルソーと靴が表示されます。

## ボディと衣装をダウンロードして試す

**[学習用一式 · ZIP 約 179 MB](https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip)** にはコード、裁断デモ、頭部のないボディ、靴、テクスチャ、衣装、動作の参照データ、衝突データが入っています。**Code → Download ZIP** と同じ内容です。展開後はオフラインで使えます。

1. デスクトップの Chrome または Edge で `examples/ac03/sample/run.html` を開き、隣の `data` フォルダーだけを選択します。データは端末内に残ります。学習版は最初からボディと靴を表示します。
2. [レイヤーの実験と Blender への書き出し](examples/ac03/README.ja.md)を参照してください。コードは MIT です。[サンプル素材](examples/ac03/sample/SAMPLE.md)はローカルでの学習用です。商用作品には自分の素材を使ってください。
3. サンプルだけを再現する場合は次の文章を Codex に貼り付けます。コマンドは展開後の `AGENTS.md` があるフォルダーで実行します。

```text
新しい空のフォルダーに ThreadFit の学習用一式をダウンロードして展開してください。
https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip
手元に完全な一式があればそれを使います。AGENTS.md、examples/ac03/README.ja.md、examples/ac03/sample/SAMPLE.md を先に読みます。
同梱の頭部のないボディと衣装だけを使い、Node.js 24 を確認し、ルートで node examples/ac03/replay.cjs と node examples/ac03/study.cjs を実行します。データ検証、1500 ステップの結果、無風と横風での 3 層の変位を報告してください。失敗時は実際のエラーを残してください。
node examples/ac03/serve.cjs を起動し、ローカル URL を教えてください。ボディとの対応、姿勢に追従する層、物理計算する層、別の衣装で作り直す部分を説明してください。実測と未確認の点を分け、素材をアップロードしたり既存のプロジェクトを上書きしたりしないでください。
```

## 裁断デモ

展開した [cut.html](cut.html) は WebGL 2 と WebAssembly SIMD が使えるブラウザーで開けます。

1. 「つかむ」を選び、固定されていない布を左ボタンで引いて離します。短く素早く動かすと布端をはじけます。クリップの固定点は動きません。
2. 「切る」で布の外側から反対側までドラッグし、残った部分をもう一度切ります。軌跡に沿って直接切断します。「つかむ」は布を引くだけです。
3. 「斜め切りをスロー再生」で物理メッシュを表示します。スペースで停止、ピリオドで1ステップ進みます。右ドラッグで回転、ホイールで拡大縮小、R で掛け直します。
4. ガーゼ、絹、綿、麻、デニム、冬物、シーツ、薄掛け布団、厚い綿布団の9種類を選べます。生地を変えても切り口が残るため、風の条件をそろえて比較する前にリセットしてください。
5. 金色の線は布の端です。標準は5分割、高精度は12分割で、断片が増えるほど高精度の負荷が大きくなります。休止した布片も再び動きます。極端に短い切断や複雑な経路は検査で拒否されることがあります。

## 再利用

- [ThreadFit 0.4.0-rc.6](ThreadFit/README.md) には C++17 のランタイム、素材、対応付け、層間の接触、Unity 連携、テストがあります。ThreadFit/cut は独立した WebAssembly モジュールです。布の模様は art.js がローカルで描画します。
- [部分スリープ](ThreadFit/docs/LOCAL_SLEEP.ja.md) 任意で有効にできます。ネイティブ CPU 版では、静止したパーツごとに処理を休止できます。Unity の GPU 版では、同じステップ内で影響を受けていない箇所の布の長さの再検査を省けます。ウェブデモの動作は従来のままです。
- 別の Codex には [AGENTS.md](AGENTS.md) を渡してください。衣装ごとに型紙、固定範囲、可動距離、素材、衝突体、動作が必要です。体に密着する層は体に追従させ、袖口や裾にはゆとりを持たせます。重ね着では同じ物理ステップ内で内側の面を外側に渡します。
- このディレクトリで、新しい出力先を指定して実行してください。Python 3.12 で同梱 WASM を使って再構築できます。テストには Node.js 24、再コンパイルには Zig 0.13.0 を使います。Windows ネイティブ版には MSVC、SDK、NumPy も必要です。詳しくは ThreadFit を参照してください。デモを開くだけなら開発環境は不要です。

```powershell
python -B build.py ../demo-build
python -B ThreadFit/cut/test.py --extended
python -B ThreadFit/cut/make.py ../cut-rebuilt.html --zig /path/to/zig.exe
```

コードは [MIT ライセンス](LICENSE) です。再配布時は著作権表示と許諾文を残してください。WebAssembly の権利表示は [THIRD-PARTY.txt](THIRD-PARTY.txt) にあります。外部 API や解析サービスには接続しません。配信時は相対パスを保ってください。
