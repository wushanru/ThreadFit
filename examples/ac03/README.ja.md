# 重ね着の実装を読む

[简体中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

[StepGame.tick](driver.cjs) · [ac_pose](src/Unified.cpp) · [BlendContact](src/BlendContact.inl) · [Inertia](src/Inertia.inl) · [Wind](src/Wind.inl) · [Audit](src/Audit.inl)

## まず再現してから構造を見る

[学習用一式をダウンロード](https://github.com/ycwdjb599-hub/ThreadFit/archive/refs/heads/main.zip)して展開し、ルートで作業します。データとビルド済み WASM は同梱されています。Chrome または Edge で `examples/ac03/sample/run.html` を開き、隣の `data` を選択します。下記のローカルサーバーが表示する URL でも開けます。ボディと靴は学習版では最初から表示され、オンライン版では非表示です。

```sh
node examples/ac03/replay.cjs
node examples/ac03/study.cjs
node examples/ac03/study.cjs --obj ac03-side.obj
node examples/ac03/serve.cjs
```

Node.js 24 の標準モジュールだけを使います。3 番目の書き出しは任意で、未使用のファイル名を指定します。最後のサーバーは Ctrl+C で停止します。

- [replay.cjs](replay.cjs) は 18 種のリソースを構成する 41 ファイルと、展開した 16 種の入力を検証します。静止、歩行、走行、旋回、急停止、複数の風を含む 1,500 ステップで、15 ステップごとに位置と法線を照合します。成功時は `PASS 1500 ticks` と表示されます。不一致のときはファイル名を記録し、新しい場所に展開し直します。[expected.json](expected.json) の値は変更しません。
- [study.cjs](study.cjs) はボディを固定し、無風の初期姿勢から +X に 5 m/s の横風を 120 ステップ与えます。ボディの静止を確認し、3 層の表示頂点の平均変位と最大変位を mm で示します。最終姿勢で 9 組の交差を検査します。ブラウザーで一時停止して調べるとボディとの 4 組も確認できます。判定はその瞬間だけです。
- Blender で `ac03-side.obj` をオブジェクトごとに分割して読み込みます。ボディ、スカート、上着、ひも、腰部分、肌着、靴、上着の縁を切り替えられます。横風を受けた 1 フレームの形状のみで、単位はメートル、Y が上です。色と動きはウェブ版で確認します。実行用データに頭部、元の Unity プロジェクト、編集用リグ、Blender プロジェクトは含まれません。出力も[素材の利用条件](sample/SAMPLE.md)に従います。

### ボディから裾まで

| 入力 | 役割 |
|---|---|
| actor + t5 | ボディと裏地の 111,486 頂点を 26,205 個の代理点で駆動 |
| t0 / t1 / t2 | スカート、上着、ひもの基準面。制御点は 756、1,026、150 |
| t3 / t4 / t6 / t8 | 腰、肌着、靴、上着の付属面は姿勢に追従。r3、r4、r8 は復元用の基準 |
| t7 / t9 | 空きスロットと弱い向かい風で走る上着の基準 |
| profile / mesh / texture / wasm | 物理パネル、表示用の対応、テクスチャ、計算モジュールの組み合わせ |

[ローダー](sample.cjs)は[一覧](sample/manifest.json)に沿ってデータを結合します。study.cjs の `form()` は代理メッシュの 3 頂点と重みから体の各頂点を復元します。`StepGame.tick → ac_pose → step → publish` の順に追ってください。ac_pose は動作の切り替え時にスカートと体・靴の接触を補正し、追加計算時に現在の支持点を渡します。体を隠しても衝突判定は続きます。

**練習** 作業用コピーで study.cjs の `o.wind = 5` だけを `2`、次に `8` に変更し、同じ姿勢・方向・時間で各層の変位と輪郭を比較します。新しい衣装は下の二層マントから始め、型紙、固定点、制御点と表示頂点の対応、衝突形状、動作を作り直します。AC03 の参照軌道はこの衣装専用です。

[走行と風を開く](https://ycwdjb599-hub.github.io/ThreadFit/run.html?lang=ja)。スカートだけを表示し、上着と帯を追加します。無風で走ってスペースキーで急停止し、次に同じ姿勢で正面、横、複数の風を比較します。「体」でトルソーと靴を確認できます。表示を消しても衝突は有効です。

| 部位 | AC03 の処理 | 別の衣装への応用 |
|---|---|---|
| 肌着 | 姿勢に従う支持面 | 密着部はスキニング。余裕のある袖口は別に動かす |
| スカート、層 0 | 歩容の基準面に慣性、風、遷移時の接触を追加 | 腰を固定。歩幅を確保する折り返しを作り、脚と靴の衝突形状を更新 |
| 上着、層 1 | 風圧が異なる走行用の基準面を混合 | 肩の縫い目と留め具を固定し、前裾は自由にする。内側の支持面を渡す |
| 帯ひも、層 2 | 独立した応答 | 結び目を固定し、先端には独自の長さと拘束を設定 |

## 1 ステップの処理

1. 60 Hz で立ち、歩き、走りの基準面を 1 − walk − run、walk、run の重みで混合します。この例では立ち 1、歩き 93、走り 112 フレームです。トラック 9 に低風圧の上着を 112 フレーム保存します。フレーム数と頂点数は衣装固有です。
2. 風をキャラクター座標で合成し、並進、回転、布の速度を考慮します。進行方向は負の Y、単位は m/s です。走行時の向かい風の重複を次のように防ぎます。

```js
const ref = useWind ? Math.min(speed, Math.max(0, speed + localWindY)) : 0
const pressureTarget = (ref / 3.24) ** 2
const alreadyIncluded = runWeight * ref
```

無風で全速走行すると ref は 3.24 です。走りの重みが 1 なら、その分の風は基準面に含まれます。同速の追い風で ref は 0 です。追加の向かい風、横風、急停止、旋回は実時間で処理します。圧力は係数 0.32 で追従し、慣性には実際の移動速度を使います。通常のスキニングでは既存の風の寄与を 0 とします。
3. 身体と靴の衝突形状を更新し、外力、拘束、接触を計算してから表示メッシュを更新します。無負荷が 52 ステップを超えると変位を減衰させ、100 ステップで追加計算を休止できます。姿勢と描画用メッシュの更新には処理時間が必要です。

## 自分の布で試す

Windows x64、VS 2022 C++、Windows SDK、Python 3.12、NumPy の環境で、リポジトリのルートから実行します。新しい出力先を使います。二層のマントにはキャラクターデータが不要です。

```powershell
cd ThreadFit
python -B build.py
python -B -X utf8 scenes.py ../new-courier --case courier --material linen
```

scenes.py の cape と courier_pose を読みます。Panel.control はローカルのメートル単位で Z が上です。pin は 0 が固定、1 が自由で、縫い目の近くで滑らかに変化させます。短い層は parent と links で主層に対応付けます。Outfit.step にローカルの poses、世界座標での root 速度、ローカルから世界への rotation、環境風 streams、現在の capsules を渡します。移動速度を二重に差し引かず、別インスタンスには内側から順に支持面を渡します。

new-courier/courier/metrics.json で固定点のずれ、伸び、層の間隔と接触を確認します。初期交差は型紙とウェイト、計算後の交差は接触範囲と順序、表示だけの交差はメッシュ対応と厚みを調べます。一時停止中の検査は現在の 13 組のみです。動作全体や別衣装の交差は別途確認します。


[Panel](../../ThreadFit/threadfit.py) · [Outfit.step](../../ThreadFit/threadfit_wardrobe/live.py) · [courier](../../ThreadFit/scenes.py) · [materials](../../ThreadFit/threadfit_materials/materials.json) · [fitting](../../ThreadFit/docs/PORT.md) · [layers](../../ThreadFit/docs/LAYERS.md) · [ordered contact](../../ThreadFit/docs/ORDERED.md) · [performance](../../ThreadFit/docs/PERFORMANCE.md)
