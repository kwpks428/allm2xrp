# 變數定義
DOCKER_BUILD_TAG = xrp-builder:latest
DOCKER_RUN = docker run --rm -v $(PWD):/app $(DOCKER_BUILD_TAG)

DATA_URL = https://data.binance.vision/data/spot/monthly
SYMBOL   = XRPUSDT
YEARS    = 2023 2024

AGG_ZIPS = $(foreach y,$(YEARS),$(foreach m,01 02 03 04 05 06 07 08 09 10 11 12,$(SYMBOL)-aggTrades-$(y)-$(m).zip))
KLINE_ZIPS = $(foreach y,$(YEARS),$(foreach m,01 02 03 04 05 06 07 08 09 10 11 12,$(SYMBOL)-1m-$(y)-$(m).zip))

.PHONY: all clean build

# 核心目標
all: xrp_clean.parquet

# Docker 映像構建
build:
	docker build -t $(DOCKER_BUILD_TAG) .

# 並行下載 + 重試 + 校驗
aggTrades/%.zip:
	@mkdir -p aggTrades klines
	wget --tries=3 --timeout=10 -q $(DATA_URL)/aggTrades/$(SYMBOL)/$* -O $@ || (echo "❌ 下載 $* 失敗" && exit 1)
	wget --tries=3 --timeout=10 -q $(DATA_URL)/aggTrades/$(SYMBOL)/$*.CHECKSUM -O $@.CHECKSUM
	sha256sum -c $@.CHECKSUM

klines/%.zip:
	wget --tries=3 --timeout=10 -q $(DATA_URL)/klines/$(SYMBOL)/1m/$* -O $@ || (echo "❌ 下載 $* 失敗" && exit 1)
	wget --tries=3 --timeout=10 -q $(DATA_URL)/klines/$(SYMBOL)/1m/$*.CHECKSUM -O $@.CHECKSUM
	sha256sum -c $@.CHECKSUM

# 解壓
aggTrades/%.csv: aggTrades/%.zip
	unzip -o -q $< -d aggTrades && touch $@

klines/%.csv: klines/%.zip
	unzip -o -q $< -d klines && touch $@

# 依賴
CSV_DEPS = $(AGG_ZIPS:%.zip=aggTrades/%.csv) $(KLINE_ZIPS:%.zip=klines/%.csv)

# 核心驗證步驟（在 Docker 容器內執行）
xrp_clean.parquet: $(CSV_DEPS) data_sanity_checker_public.py
	$(DOCKER_RUN) python data_sanity_checker_public.py

# 清理
clean:
	rm -rf aggTrades klines xrp_clean.parquet