// SameBoyコアを使う自動テスト用ランナー
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gb.h"
static GB_gameboy_t gb; static uint32_t px[256*224]; static FILE*af; static const char*bd;
static uint32_t enc(GB_gameboy_t*g,uint8_t r,uint8_t gr,uint8_t b){return r|gr<<8|b<<16|0xff000000u;}
static void smp(GB_gameboy_t*g,GB_sample_t*s){ if(af) fwrite(s,sizeof*s,1,af);}
static uint8_t rd(unsigned bank,unsigned a){ size_t sz;uint16_t bk;uint8_t*p;
 if(a>=0xA000&&a<0xC000){p=GB_get_direct_access(&gb,GB_DIRECT_ACCESS_CART_RAM,&sz,&bk);return p[bank*0x2000+a-0xA000];}
 if(a>=0xC000&&a<0xE000){p=GB_get_direct_access(&gb,GB_DIRECT_ACCESS_RAM,&sz,&bk);return p[a-0xC000];}
 return GB_safe_read_memory(&gb,a);}
static double prof[64*0x4000];
static char*noin(GB_gameboy_t*g){return 0;}
int main(int c,char**v){ // rom model(dmg|cgb) bootdir
 // model: dmg / cgb(=E版) / cgb0 cgbA .. cgbE (基板の版) / agb
 int m=GB_MODEL_DMG_B; if(!strncmp(v[2],"cgb",3)){char r=v[2][3]; m=!r?GB_MODEL_CGB_E:r=='0'?GB_MODEL_CGB_0:GB_MODEL_CGB_A+(r-'A');} else if(!strcmp(v[2],"agb"))m=GB_MODEL_AGB_A;
 GB_init(&gb,m); char b[2048]; snprintf(b,sizeof b,"%s/%.3s_boot.bin",v[3],v[2]); if(GB_load_boot_rom(&gb,b))return 1; if(GB_load_rom(&gb,v[1]))return 2;gb.boot_rom_finished=0;
 if(getenv("SB_RAM"))gb.mbc_ram_size=atoi(getenv("SB_RAM")); // カートリッジRAMを減らして試す
 GB_set_async_input_callback(&gb,noin);GB_set_input_callback(&gb,noin);
 GB_set_pixels_output(&gb,px);GB_set_rgb_encode_callback(&gb,enc);GB_set_sample_rate(&gb,48000);GB_apu_set_sample_callback(&gb,smp);
 GB_set_rendering_disabled(&gb,true);GB_set_turbo_mode(&gb,true,true);
 char cmd[32];unsigned a,n,bk;double tot=0;
 while(scanf("%31s",cmd)==1){
  if(!strcmp(cmd,"ms")){scanf("%u",&n);double t=0,e=n*8388.608;while(t<e)t+=GB_run(&gb);tot+=t;}
  else if(!strcmp(cmd,"until")){unsigned val,maxs;scanf("%x %u %u",&a,&val,&maxs);double t=0,e=maxs*8388608.0;while(t<e&&rd(0,a)!=val){for(int i=0;i<200;i++){unsigned p0=GB_get_registers(&gb)->pc,bk0=p0<0x4000?0:gb.mbc_rom_bank;double dt=GB_run(&gb);t+=dt;if(p0<0x8000)prof[bk0*0x4000+(p0&0x3fff)]+=dt;unsigned pc=GB_get_registers(&gb)->pc;static unsigned h[32],hb[32],hi,lp;if(pc-lp>4){h[hi&31]=lp;hb[hi++&31]=gb.mbc_rom_bank;h[hi&31]=pc;hb[hi++&31]=gb.mbc_rom_bank;}lp=pc;if(pc>=0x8000&&pc<0xff00&&pc){printf("CRASH pc %04x sp %04x:",pc,GB_get_registers(&gb)->sp);for(int k=8;k<32;k++)printf(" %x:%04x",hb[(hi+k)&31],h[(hi+k)&31]);printf("\nTIMEOUT\n");exit(3);}}}tot+=t;printf("until %s %.3f s\n",t<e?"ok":"TIMEOUT",t/8388608.0);}
  else if(!strcmp(cmd,"key")){unsigned k,d;scanf("%u %u",&k,&d);GB_set_key_state(&gb,k,d);}
  else if(!strcmp(cmd,"poke")){unsigned x;scanf("%x %u",&a,&x);size_t sz;uint16_t q;uint8_t*p=GB_get_direct_access(&gb,GB_DIRECT_ACCESS_RAM,&sz,&q);p[a-0xC000]=x;}
  else if(!strcmp(cmd,"dump")){char f[512];scanf("%u %x %u %511s",&bk,&a,&n,f);FILE*o=fopen(f,"wb");for(unsigned i=0;i<n;i++){fputc(rd(bk+(a>=0xA000&&a<0xC000?i>>13:0),a>=0xA000&&a<0xC000?0xA000+((a-0xA000+i)&0x1fff):a+i),o);}fclose(o);}
  else if(!strcmp(cmd,"shot")){char f[512];scanf("%511s",f);GB_set_rendering_disabled(&gb,false);double t=0;while(t<8388608/15.)t+=GB_run(&gb);GB_set_rendering_disabled(&gb,true);FILE*o=fopen(f,"wb");fprintf(o,"P6 160 144 255\n");for(int i=0;i<160*144;i++)fwrite(&px[i],3,1,o);fclose(o);}
  else if(!strcmp(cmd,"audio")){char f[512];scanf("%511s",f);if(af)fclose(af);af=strcmp(f,"off")?fopen(f,"wb"):0;}
  else if(!strcmp(cmd,"prof")){FILE*o=fopen(getenv("SB_PROF"),"w");for(int i=0;i<64*0x4000;i++)if(prof[i])fprintf(o,"%x %x %.0f\n",i>>14,(i&0x3fff)|(i>>14?0x4000:0),prof[i]);fclose(o);}
  else if(!strcmp(cmd,"raw")){char f[512];scanf("%u %511s",&n,f);size_t sz;uint16_t q;uint8_t*p=GB_get_direct_access(&gb,n?GB_DIRECT_ACCESS_RAM:GB_DIRECT_ACCESS_CART_RAM,&sz,&q);FILE*o=fopen(f,"wb");if(p)fwrite(p,1,sz,o);fclose(o);} // 0=カートリッジRAM 1=WRAM 全体
  else if(!strcmp(cmd,"pc")){printf("pc %04x\n",GB_get_registers(&gb)->pc);}
  fflush(stdout);
 } return 0;}
