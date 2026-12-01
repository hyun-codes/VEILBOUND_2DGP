# 에셋

타이틀 저수조 배경은 `ui/title_reservoir.png`에 있다. 타이틀에서 사용하는 [Cinzel 라이선스](ui/fonts/Cinzel-OFL.txt)는 글꼴과 함께 넣었다.

오프닝 배수로는 `environments/story/opening_surface.png`의 원본 석교 위에서 시작한다. 붕괴할 때는 다리의 가운데를 원본에서 잘라 떨어뜨리고, 그 자리에 ImageGen 기본 도구로 만든 `opening_gap.png`를 표시한다. 낙하물과 먼지는 같은 폴더의 `opening_wall.png`와 `opening_dust.png`를 사용하며, 먼지 이미지는 24×12 셀 세 칸이다.

수직 배수로 낙하 배경은 같은 폴더의 `opening_shaft.png`다. ImageGen 기본 도구 원화를 266×432로 최근접 축소하고, 아래로 가속하는 카메라에 맞춰 그중 266×200 영역을 표시한다.

<details>
<summary>수직 배수로 배경 생성 프롬프트</summary>

> One tall portrait pixel-art background plate for a 2D side-scrolling cinematic, an extremely deep vertical drainage shaft below a ruined stone bridge. Flat on side-on view like a vertical platformer cutaway, native game pixel-art resolution about 266 wide x 432 tall, hard-edged square handcrafted pixel clusters, no perspective vanishing point. Both sides show the old dark slate blue and charcoal wet masonry walls with irregular inward silhouettes, alternating horizontal seams, a few broken pipes, pale damp streaks, and worn metal ribs that will rapidly pass upward during a downward vertical scroll. Walls occupy only the outer 25 percent on both sides. The full central 50 percent stays a legible dark bluish fog void top to bottom so two small yellow and teal player characters can be drawn visibly against it. No floors, platforms, bridges, bars, beams, or objects crossing the center anywhere. Deep cool palette matching a rainy weathered stone bridge, subtly darker lower down, moderate brightness for clearly readable moving wall details. No people, no lettering, no border, no speed lines, no film grain, no extra layers, no white backdrop.

</details>

<details>
<summary>오프닝 배수로와 붕괴 에셋 생성 프롬프트</summary>

> Original side-on background plate for a 2D pixel-art puzzle platformer cinematic, VEILBOUND, landscape 4:3. Overcast somber countryside after rain. Abandoned old stone drainage viaduct with a large dark arch, rusted gate silhouette and distant wet mossy field, muted slate blue and charcoal green, sparse long grass. Head-on flat side scroller camera, clean retro hard-edge pixel clusters suitable for 264x200 nearest-neighbor. Foreground figure scale tiny, muted mood. Keep lower half under arch a simple dark receding background and never put a horizontal traversable platform or ground surface in front, since separate walkable wet slate chunks will be composited over this background at ~71 percent of scene height. No characters, no text, no glow, no bright sun, no foreground railing.

> Repair this original 4:3 side-view pixel art background as an alternate COLLAPSED bridge plate for an animation. Match the input same shot, exact edge-to-edge camera and layout, original somber blue palette and sharp game-pixel scale. Preserve all surroundings and especially the rusty gate entirely on the upper-left, the stone opening, trees, distant marsh and both pipe outlets, pixel aligned. Remove only a narrow central bay just to the RIGHT of the rusted gate: x from roughly 42% to 63% of full image width, at height 29% to 46% from top. The existing horizontal masonry deck and underlying crown of the big central arch in that bay have BROKEN OFF and are entirely missing. Make a legible full vertical gap connecting the misty distant open field above to the deep air of the arched void below, with torn blunt vertical cut-off edges stopping at the sides of the gap. Across the removed central bay there must be zero horizontal stone deck, stone rim, intact arch, connecting lip, wall, bridge, floor or other walkable surface at ANY height. Fill the opening with low contrast misty dim depth, softly matching the old marsh at the top and dark slate arch interior at bottom. Keep rest of the source picture like a before/after registration pair, no crop, no new structures, no fallen elements floating in the hole, no person, no writing or labels. This is a background clean plate, matching the intact reference with only that specific narrow section removed.

> A single isolated retro 2D PIXEL ART asset: one broken jagged chunky rectangular wall chunk made from several cracked soot-blue gray masonry bricks, front elevation, dark desaturated blue slate and thin pale slate highlights, can look good scaled to 18 game pixels. Full crisp rock silhouette with generous empty margin. True transparent alpha, literally entirely empty pixels beyond the sprite. No canvas color, no drop shadow, no cast shadow, no soft background, no border or additional objects. No gradients or glows. Same flat old platformer pixel craft as a wet underground dungeon.

> Exactly three pale dusty gray-brown pixel art impact-cloud sprite silhouettes on one wide transparent horizontal strip, left compact dense angular puff, middle wider spreading low cloud, right four or five widely spaced faint dust clusters. Hard square pixel clusters only. Align all three at a common invisible bottom line, generous empty space between silhouettes. No background of any kind, NO WHITE, no cell grid, no drop shadow, no blur, no ambient haze, no gradients. Real transparent alpha outside each cloud. Minimal classic 2D game asset, works when shrunk to 20 game pixels.

</details>

잠긴 문과 사슬 우물 안내에는 [Gowun Batang Regular](https://github.com/google/fonts/tree/main/ofl/gowunbatang)에서 안내 문구와 숫자 0~9의 글자만 남긴 `ui/fonts/GowunBatang-Hints.ttf`를 사용한다. 문구를 변경할 때는 `game/lantern_view.py`의 `exit_hint`와 `chain_hint`에 필요한 글자가 모두 포함되도록 다시 추출한다. [Gowun Batang 라이선스](ui/fonts/GowunBatang-OFL.txt)

스토리 캠페인의 새 배경 네 장과 공유 통로, 젖은 석재는 ImageGen의 빗물 시설 배경판과 석재 원화를 잘라 배치한 이미지다. `characters/story`의 동생과 기상 동작도 ImageGen 기본 도구로 제작했다. `characters/story/wake.png`는 원화를 최근접 축소해 같은 발 높이로 정렬한 24×22 셀 12개를 담는다. 마지막에 실제 게임 대기 자세로 이어진다.

<details>
<summary>기상 애니메이션 생성 프롬프트</summary>

> Create a production-ready 12-frame pixel art waking-up animation sheet for the exact same original VEILBOUND mustard hooded child in the references. First reference provides design and key posture, second tiny sprite provides pixel style and final idle silhouette. Show exactly 12 isolated images of THIS SAME character in a precise 4-column × 3-row regular grid, chronological row-major reading order. Transparent background, no checkerboard, no lines or text, ample 15% cell gutters. Within each cell use same camera side-view facing right, uniform character scale, root stable near horizontal center, common invisible floor at 80% of each cell. Keep proportions and plain muted mustard pointed hood, face is dark and hidden, plain yellow coat and black-brown boots, strictly empty hands and no accessories. Low-res hard-edge integer pixel clusters, intended 28×22 at game scale. The sequence is progressive, no reuse, no major leap between cells. Row one: (1) curled compactly on the side belly almost on the floor, (2) curled but hood lifts a tiny amount and hand slides forward, (3) head rises higher, elbow on floor, (4) palm plants forward, shoulder lifts. Row two: (5) weight on hands and both knees, hips a little lifted, (6) one boot plants under hips, head low, (7) one knee up, back stays leaning, steady hand presses on raised thigh, (8) shifts weight over that planted foot and lifts hips with knees still deeply bent. Row three: (9) hips halfway up, both feet in contact, arms lowering, (10) legs almost straight, still leaning forward, (11) upright but chin tucked, arms dropping to neutral, (12) full neutral standing facing right, head up, match the reference standing idle. Breathing, heavy sleepy body language, consistent hood and same bone lengths, shifts of pressure carry over. No extra characters or scenery.

</details>

Stage 1 전용 배경과 공용으로 쓸 수 있는 지형·소품 PNG를 직접 제작했다. 좌표와 충돌은 Tiled의 방 데이터가 결정한다.

- `environments/stage_01/pump_hall.png`는 방 크기에 맞춘 264×200 배경이다.
- `environments/stage_01/lantern_darkness.png`는 빛의 중심부터 가장자리까지 어두워지는 221×221 투명도 마스크다. 등불 위치와 상태에 맞춰 확대해 그린다.
- `tiles/stone_ledge.png`와 `tiles/lantern_ledge.png`는 가로로 반복해 그리는 16×16 바닥과 16×5 발판이다.
- `props/exit_door.png`는 13×24 셀 두 개에 일반 문과 도착 후 문을 담았다.
- `characters/player/raincoat_child.png`는 21×22 셀 일곱 개에 대기, 걷기 네 장, 상승, 낙하를 담았다. 발 기준점은 (10, 20), 가슴 구멍의 중심은 (10, 13)이다.
- `characters/player/raincoat_child_death.png`는 같은 기준점을 사용하는 21×22 셀 여섯 장에 노란 후드 아이가 쓰러지는 모션을 담았다.
- `props/light_orb.png`는 바닥·받침대에 놓인 구슬, 고정 조명, 가슴에 끼운 광원을 담았다. `props/lantern_socket.png`(10×7)는 구슬 받침대에 재사용한다.

`props/beacon_fire.png`는 ImageGen 기본 도구로 만든 투명 불꽃 아틀라스다. 위쪽은 12×12 불꽃 네 자세, 아래쪽은 각 열 첫 4×4에 밝은 불티부터 어두운 불티까지 담는다. 켜진 등잔마다 다른 위상으로 재생한다.

<details>
<summary>불꽃 생성 프롬프트</summary>

> A production sprite atlas of fire VFX for an original side-view pixel-platformer. Exactly EIGHT distinct tiny-scale retro hard-edged pixel-art fire shapes, FOUR columns and TWO rows, equal size cells with generous fully transparent gutters. In top row: four frames of a stationary small torch flame flickering slowly, the shape alternates between left, tall, right, compressed, root at identical center-bottom in each cell, matte dull vermilion outline, gold body, pale golden tiny hot center. In bottom row: four different isolated small fire embers, one per cell, each an individual simple pixel-cluster shape, from brightest pale amber tiny cross to dim red speck. Each ember is relatively easy to crop in its own cell. Square pixel clusters with deliberately low detail produced for final first-row flames only 9 x 10 game pixels and bottom-row embers 1 to 3 pixels wide. Transparent background everywhere, no bloom, no smoke, no floor, no labels, no lantern body, no handles, no spatial shadows, no checkerboard pattern baked in. Landscape, evenly spaced sprite sheet. Moderately warm and aged torchlight to suit bleak dark blue industrial ruins.

</details>

Stage 2의 발판은 `tiles/stage_02/`의 기계 부품 세 종류를 사용한다. 구부러진 배관은 완만한 계단, 깨진 기어는 가파른 층계, 터빈 날개는 기울어진 착지면으로 그렸다. Tiled에서 볼 수 있는 발판 배치와 충돌 윤곽은 [맵 편집 안내](../maps/README.md)에 있다.

스토리 2번 방의 `props/dungeon_traps.png`는 ImageGen으로 만든 투명 스프라이트를 최근접 축소한 24×16 네 칸이다. 왼쪽부터 낙하석, 압력판, 금 간 석재, 낙하 파편이다. 발동 시간과 충돌 위치는 맵과 방 상태에서 관리한다.

`props/rust_spears.png`는 ImageGen으로 만든 바닥 틈(24×6)과 녹슨 창 세 자루(24×20)다. 창이 올라오는 높이에 맞춰 시트 위쪽부터 잘라 바닥 위에 표시한다. 발판은 기존 `props/pressure_treadle.png`를 사용한다.

5·7·8번 방은 각각 `environments/story/` 아래의 `shaft`, `stairs`, `sump` 배경과 바닥을 사용한다. ImageGen 원화를 게임 해상도로 축소했고 16×16 바닥은 녹슨 철판, 청록 석재, 이끼 낀 타일로 구분했다. `ui/stage_previews.png`의 해당 카드도 실제 게임 렌더로 갱신했다.

ImageGen 원화를 자르고 최근접 축소한 새 함정 그림은 `props/falling_boulder.png`(32×28)와 `props/side_ram.png`(20×16 두 칸)다. 후자는 수평 압착벽 본체와 벽에 남는 장착부다. 마지막 방의 `props/escape_winch.png`는 왼쪽 22×22 레버와 오른쪽 24×26 승강기다. `props/hoist_anchor.png`는 천장에 고정된 32×18 도르래와 반복해서 그리는 7×16 사슬이다. `environments/story/service_exit.png`(320×213)는 ImageGen으로 만든 지상 출구 전용 배경이다. 어두운 석조 정비 통로가 오른쪽 새벽 산비탈로 이어지고 수평 바닥 윗선을 10스테이지 상단 통로에 맞춘다.

9번 방의 ImageGen 원화는 `environments/story/chain_well.png`(384×256)와 `props/chain_lamp.png`(15×24)로 사용한다. 배경은 중앙이 비어 있는 어두운 석조 수문이고, 등불은 기존 사슬 스프라이트를 윗고리에 연결한 투명 철제 등불이다.

`ui/stage_previews.png`는 실제 방을 pico2d로 렌더링해 자른 120×84 사진 열 장이다. 각 방의 지형을 읽기 쉽도록 카드 촬영에서만 광원 반경을 넓혔다. `ui/stage_lock.png`는 ImageGen에서 만든 녹슨 사슬(80×12)과 황동 자물쇠(24×30)를 담는다. 해금 중에는 사슬을 나눠 회전시키고 자물쇠를 떨어뜨린다.

Stage 2의 `environments/stage_02/hoist_chain.png`는 사슬 고리와 톱니를 두 줄로 나눠 각 131×75 프레임 여덟 개를 담는다. 고리는 운반대가 이동할 때 최대 2화면 픽셀 위아래로 움직이며, 톱니는 고정된 축에서 회전한다. `props/chain_carriage.png`는 사슬을 따라 움직이는 13×13 광원 운반대다.

Stage 3의 투광기는 `props/projector_stand.png`와 회전하는 구리·은색 렌즈 헤드로 구성한다. `props/lens_receiver.png`의 두 셀은 벽에 붙은 수광부의 소등·점등 상태다.

`props/brass_key.png`는 Stage 2와 Stage 3에서 사용하는 14×10 황동 열쇠다. 열쇠 오브젝트의 가운데와 바닥을 기준으로 놓이며 방의 조명에 따라 드러난다.

`props/cargo_crate.png`는 Stage 4의 16×16 운반 상자다. 금속 모서리와 대각 보강대로 일반 발판과 구분한다.

Stage 6의 배경은 `environments/stage_06/reservoir_hall.png`, 투입관과 배수 배관은 같은 폴더의 `pump_fittings.png`에 있다. 물은 `reservoir_water.png`의 표면 프레임 두 장을 반복하며, `props/drain_valve.png`는 밸브의 소등·전원·배수 방향 상태를 그린다.
