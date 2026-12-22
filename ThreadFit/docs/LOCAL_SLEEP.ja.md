# 布の部分休止と再開

[简体中文](LOCAL_SLEEP.md) · [English](LOCAL_SLEEP.en.md) · [移植の手順](PORT.md)

既存の衣装に追加できる二つの独立した機能です。動作確認の対象は Windows x64、AVX2、C++17、Unity C# です。従来の呼び出しは初期設定のまま使えます。ブラウザー版の試着室と裁断デモは別の実装です。

| 利用中の構成 | 入口 | 省ける処理 |
| --- | --- | --- |
| 通常の CPU 布パネル | 作成後に一度だけ `Cloth.local_sleep(8)` を呼ぶ | 動いているパーツは計算を続け、安定したパーツの結果を再利用 |
| GPU 上に頂点位置がある場合 | [ThreadFitStretch.cs](../unity/ThreadFitStretch.cs) と [ThreadFitStretch.compute](../unity/ThreadFitStretch.compute) | 各ステップの初回は全点を調べ、以降は変化の及ぶ範囲を再計算 |
| 参照姿勢、局所的な風、接触の多い衣装 | 全量計算の結果を保存 | 入力変化、最終メッシュ、接触と処理時間を検証 |

## Codex 向けの確認手順

[AGENTS.md](../AGENTS.md) の環境を使い、ThreadFit サブフォルダーから実行します。キャラクターや記録済みの布の動きは不要です。

```powershell
python -B -X utf8 build.py
python -B -X utf8 inspection/test_sleep.py
python -B -X utf8 inspection/bench_sleep.py
python -B -X utf8 check.py ../check-local-01 --bench
```

出力先は新しいフォルダーを指定します。ベンチマークの配列は無効、有効の順です。各行は 720 ステップの Python 呼び出しを測り、既存の姿勢の送信、CPU 計算、表示頂点の復元を含みます。姿勢生成、比較、法線、テクスチャ、描画の時間は含みません。移植先の衣装でも同じ動作、カメラ、風、精度、メッシュを使って、最終形状、貫通、中央値、P95 を比べてください。静止時の短縮率は走行時にそのまま適用できません。

### CPU

```python
from threadfit import Cloth

with Cloth(profile, mesh) as cloth:
    cloth.local_sleep(8)
    for inputs in motion:
        xyz = cloth.step(**inputs)
        # cloth.sleeping() で各パーツの状態を計算順に取得
    cloth.local_sleep(0)
```

`profile` と `mesh` は同じ `compile_outfit` の出力を使います。`motion` は各ステップの引数をまとめた辞書の列です。姿勢、支持面、衝突カプセル、風の入力は毎ステップ送ってください。返された配列は書き換えず、履歴を残すときはコピーします。

- C では `fit_local_sleep(handle, quiet_steps)` と `fit_sleeping(handle, part)` を使います。Unity では初期化時に `LocalSleep(8)`、各ステップで `Step60`、確認時に `Sleeping(i)` を呼びます。再設定すると全パーツが再開します。0 で無効にして記録領域を解放します。2 ～ 36000 で有効です。制御点ごとに 36 バイトを確保します。
- 入力が安定し、計測速度がゼロで、変位、前回変位、速度が連続してバイト単位で一致した場合だけ結果を再利用します。変更後は加速度などの履歴を消化するためにさらに 3 ステップ計算します。微風や低速だけでは休止しません。
- 姿勢、支持面、カプセル、風、外力、ルート移動、瞬間移動、表面設定の変化で再計算します。内側が動く間は依存する外側も更新します。別インスタンス間は[内側から順に](ORDERED.md)支持面を渡します。非表示でも支持面が必要な場合があります。
- 自己衝突、開口部の圧力、空間的な風、奇数のサブステップ、ゼロ以外の詳細度、専用の参照駆動、ワーカープールでは保守的な経路を使います。全区間で休止しない場合もあります。速度のしきい値で裾を固定しないでください。

### GPU

同じメートル単位のローカル座標で、静止形状と同じ頂点数の float3 構造化 `ComputeBuffer` を用意します。ストライドは 12 です。三角形から双方向の隣接関係を作り、静止長が 0.024 ミリ未満の辺を除きます。可動率は 0 が固定、1 が自由で、初期値は 1 です。UV の継ぎ目の重複頂点はホスト側で同期します。

```csharp
// 初期化
var stretch = new ThreadFit.ThreadFitStretch(shader, rest, triangles, mobility);
// 各ステップで最終接触、縫い目、法線の再計算より前に実行
stretch.Solve(xyz, passes: 5, reuse: true);
// 終了時またはトポロジー変更時
stretch.Dispose();
```

長さを補正する既存の GPU 処理を置き換えるための機能です。CPU の補正と二重に適用すると素材の動きが変わります。複数の属性が混在したバッファーは変換が必要です。反復中は外部から位置を書き換えません。各ステップの初回は全点を調べます。補正した頂点と隣接点に印を付け、次の反復で再計算します。印のない点は二つの位置バッファーで一致しています。風、衝突、動きの履歴は引き続き更新します。

- 同じ入力で `reuse: false` と `true` を比較します。別のコピーで `CheckSkips` を使うと、補正を実行して省略数を同期取得します。検証時だけ使います。実際の衣装に合った長さと素材の設定を維持してください。
- Unity では実行用の二つのスクリプトと compute ファイルを通常のフォルダーに置き、[ThreadFitSleepCheck.cs](../unity/ThreadFitSleepCheck.cs) を Editor に置きます。グラフィックスを有効にして `ThreadFit.ThreadFitSleepCheck.Check` を実行します。CPU の確認には対応 DLL と、独立した布 2 枚から生成した Fabric.bytes を指す環境変数 `THREADFIT_SLEEP_SAMPLE` を用意します。
- エディターがない場合は VS x64 Native Tools で [stretch_gpu.cpp](../inspection/stretch_gpu.cpp) の冒頭の手順を使います。D3D11 の計算とバッファーの順序を検証できます。エディターへのインポートは別途確認します。計測には診断用の読み戻しを切り、GPU タイムスタンプを使います。

公開部分には汎用コードと合成テストを収録しています。非公開キャラクター、衣装固有の姿勢生成と内部 GPU 処理全体は含まれません。移植先で再検証してください。
