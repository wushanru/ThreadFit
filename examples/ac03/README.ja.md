# 重ね着の実装を読む

[简体中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

[StepGame.tick](driver.cjs) · [ac_pose](src/Unified.cpp) · [BlendContact](src/BlendContact.inl) · [Inertia](src/Inertia.inl) · [Wind](src/Wind.inl) · [Audit](src/Audit.inl)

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

## 参照結果を検証する

ここには実際のドライバー、専用 C++ ソース、検証値が含まれます。main には衣装と身体データを含めません。利用許可のあるローカルデータがあれば、ルートから Node.js 24 で `node examples/ac03/replay.cjs <オフライン版run.htmlまたは静的サイトのフォルダー>` を実行します。入力 16 個を確認し、1,500 ステップの位置と法線を 15 ステップごとに検証します。上記のマント例は単独で実行できます。
[Panel](../../ThreadFit/threadfit.py) · [Outfit.step](../../ThreadFit/threadfit_wardrobe/live.py) · [courier](../../ThreadFit/scenes.py) · [materials](../../ThreadFit/threadfit_materials/materials.json) · [fitting](../../ThreadFit/docs/PORT.md) · [layers](../../ThreadFit/docs/LAYERS.md) · [ordered contact](../../ThreadFit/docs/ORDERED.md) · [performance](../../ThreadFit/docs/PERFORMANCE.md)
