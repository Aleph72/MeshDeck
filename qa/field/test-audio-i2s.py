import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
source = (root / "src/AudioThread.h").read_text()
start = source.index("class SafeAudioOutputI2S")
end = source.index("\n#endif", start)

pre = "#include <cassert>\n#define LOG_WARN(...) ((void)0)\n#define LOG_INFO(...) ((void)0)\n#define MALLOC_CAP_DMA 1\nint heap_caps_get_free_size(int){return 1;} int heap_caps_get_largest_free_block(int){return 1;}\nusing esp_err_t=int; using i2s_port_t=int; using i2s_mode_t=int;\nenum {ESP_OK=0,ESP_ERR_NO_MEM=257,I2S_MODE_MASTER=1,I2S_MODE_TX=2,I2S_BITS_PER_SAMPLE_16BIT=16,I2S_CHANNEL_FMT_RIGHT_LEFT=0,I2S_COMM_FORMAT_STAND_MSB=0,I2S_COMM_FORMAT_STAND_I2S=1,ESP_INTR_FLAG_LEVEL1=1,I2S_MCLK_MULTIPLE_256=256,I2S_BITS_PER_CHAN_DEFAULT=0,I2S_PIN_NO_CHANGE=-1};\nstruct i2s_config_t {int mode,sample_rate,bits_per_sample,channel_format,communication_format,intr_alloc_flags,dma_buf_count,dma_buf_len; bool use_apll,tx_desc_auto_clear; int fixed_mclk,mclk_multiple,bits_per_chan;};\nstruct i2s_pin_config_t {int mck_io_num,bck_io_num,ws_io_num,data_out_num,data_in_num;};\nint stage=0,pins=0,zeros=0,rates=0,uninstalls=0,installs=0;\nint i2s_driver_install(int,i2s_config_t* c,int,void*){++installs; return stage==1?1:(stage==5 || (stage==6 && c->dma_buf_count>4) || (stage==7 && c->dma_buf_count>2) ? ESP_ERR_NO_MEM : 0);}\nint i2s_set_pin(int,i2s_pin_config_t*){++pins;return stage==2?1:0;}\nint i2s_zero_dma_buffer(int){++zeros;return stage==3?1:0;}\nint i2s_set_sample_rates(int,int){++rates;return stage==4?1:0;}\nvoid i2s_driver_uninstall(int){++uninstalls;}\nclass AudioOutputI2S {public: enum {EXTERNAL_I2S,APLL_ENABLE=1}; AudioOutputI2S(int,int){} virtual bool begin(){return true;} protected: bool i2sOn=false,lsb_justified=false,use_mclk=false; int portNo=1,dma_buf_count=8,use_apll=0,mclkPin=0,bclkPin=1,wclkPin=2,doutPin=3,hertz=22050; int AdjustI2SRate(int x){return x;} };\n"
post = "\nint main(){for(stage=1;stage<=4;++stage){pins=zeros=rates=uninstalls=installs=0; SafeAudioOutputI2S out; assert(!out.begin()); assert(uninstalls==(stage!=1)); assert(installs==1); assert(pins==(stage>=2)); assert(zeros==(stage>=3)); assert(rates==(stage>=4));} stage=5; pins=zeros=rates=uninstalls=installs=0; { SafeAudioOutputI2S out; assert(!out.begin()); assert(installs==3 && pins==0 && uninstalls==0); } for(stage=6;stage<=7;++stage){pins=zeros=rates=uninstalls=installs=0; SafeAudioOutputI2S out; assert(out.begin()); assert(installs==stage-4 && pins==1 && zeros==1 && rates==1 && uninstalls==0); assert(out.begin()); assert(installs==stage-4);} stage=0; pins=zeros=rates=uninstalls=installs=0; SafeAudioOutputI2S out; assert(out.begin()); assert(out.begin()); assert(installs==1 && pins==1 && zeros==1 && rates==1 && uninstalls==0);}\n"

with tempfile.TemporaryDirectory(prefix="meshdeck-i2s-") as temp:
    cpp = Path(temp) / "test.cpp"
    binary = Path(temp) / "test"
    cpp.write_text(pre + source[start:end] + post)
    subprocess.run(
        [
            "clang++",
            "-std=c++17",
            "-fsanitize=address,undefined",
            "-g",
            str(cpp),
            "-o",
            str(binary),
        ],
        check=True,
    )
    subprocess.run([str(binary)], check=True)
    print("PASS: I2S failures, cleanup, retries and successful initialization")
