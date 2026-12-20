# ThreadFit · リアルタイムの布実験室

[简体中文](README.md) · [English](README.en.md)

**[布を切る・引く](https://ycwdjb599-hub.github.io/ThreadFit/cut.html?lang=ja)**　·　**[走行と風](https://ycwdjb599-hub.github.io/ThreadFit/run.html?lang=ja)**　·　[実験室を開く](https://ycwdjb599-hub.github.io/ThreadFit/?lang=ja)

ブラウザーで布を切るか、重ね着した衣装を走らせ、旋回や急停止を試せます。接触、相対風、慣性の違いを観察できます。インストール不要。走行デモの初回読み込みは約 173 MB です。デスクトップ環境を推奨します。

**[衣装の実装手順](examples/ac03/README.ja.md)** · [Codex](AGENTS.md) · [C++](ThreadFit/runtime/src/ThreadFit.h) · [WASM](examples/ac03/driver.cjs)

Shift と WASD で走り、スペースキーで急停止します。「複数の風」を選び、レイヤーでスカート、上着、帯の動きを見比べます。「体」で頭部のないトルソーと靴が表示されます。

main ブランチには、デモの制御、布の計算、メッシュ対応付け、接触判定の MIT コードが含まれます。走行例は基準形状に実時間の外力応答を加えます。衣装、テクスチャ、トルソーと動作データは[別条件](https://ycwdjb599-hub.github.io/ThreadFit/SAMPLE.md)で、main には含まれません。

## 裁断デモ

展開した [cut.html](cut.html) は WebGL 2 と WebAssembly SIMD が使えるブラウザーで開けます。

1. 「つかむ」を選び、固定されていない布を左ボタンで引いて離します。短く素早く動かすと布端をはじけます。クリップの固定点は動きません。
2. 「切る」で布の外側から反対側までドラッグし、残った部分をもう一度切ります。軌跡に沿って直接切断します。「つかむ」は布を引くだけです。
3. 「斜め切りをスロー再生」で物理メッシュを表示します。スペースで停止、ピリオドで1ステップ進みます。右ドラッグで回転、ホイールで拡大縮小、R で掛け直します。
4. ガーゼ、絹、綿、麻、デニム、冬物、シーツ、薄掛け布団、厚い綿布団の9種類を選べます。生地を変えても切り口が残るため、風の条件をそろえて比較する前にリセットしてください。
5. 金色の線は布の端です。標準は5分割、高精度は12分割で、断片が増えるほど高精度の負荷が大きくなります。休止した布片も再び動きます。極端に短い切断や複雑な経路は検査で拒否されることがあります。



## 再利用

- [ThreadFit 0.4.0-rc.5](ThreadFit/README.md) には C++17 のランタイム、素材、対応付け、層間の接触、Unity 連携、テストがあります。ThreadFit/cut は独立した WebAssembly モジュールです。布の模様は art.js がローカルで描画します。
- 別の Codex には [AGENTS.md](AGENTS.md) を渡してください。衣装ごとに型紙、固定範囲、可動距離、素材、衝突体、動作が必要です。体に密着する層は体に追従させ、袖口や裾にはゆとりを持たせます。重ね着では同じ物理ステップ内で内側の面を外側に渡します。
- このディレクトリで、新しい出力先を指定して実行してください。Python 3.12 で同梱 WASM を使って再構築できます。テストには Node.js 24、再コンパイルには Zig 0.13.0 を使います。Windows ネイティブ版には MSVC、SDK、NumPy も必要です。詳しくは ThreadFit を参照してください。デモを開くだけなら開発環境は不要です。

```powershell
python -B build.py ../demo-build
python -B ThreadFit/cut/test.py --extended
python -B ThreadFit/cut/make.py ../cut-rebuilt.html --zig /path/to/zig.exe
```

コードは [MIT ライセンス](LICENSE) です。再配布時は著作権表示と許諾文を残してください。WebAssembly の権利表示は [THIRD-PARTY.txt](THIRD-PARTY.txt) にあります。外部 API や解析サービスには接続しません。配信時は相対パスを保ってください。