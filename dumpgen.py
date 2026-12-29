"""元のエンジンに、重みと途中の値を書き出す処理を足した ref/dump.cpp を作る"""
s=open('ref/awa_tts.cpp').read()
h='static bool synthesize_pcm(const Model& M'
v='    awa_vocode_tier3(f0.d,'
assert s.count(h)==1 and s.count(v)==1
s=s.replace(h,'''static FILE* DF;static void dmp(const char*n,const void*p,int c){int l=std::strlen(n);std::fwrite(&l,4,1,DF);std::fwrite(n,1,l,DF);std::fwrite(&c,4,1,DF);std::fwrite(p,4,c,DF);}
#define DV(v) dmp(#v,v.d,v.n)
#define DM(v) dmp(#v,M.v.d,M.v.n)
#define DA(v) dmp(#v,M.v,sizeof(M.v)/4)
'''+h)
s=s.replace(v,'''    DF=std::fopen("dump.bin","wb");
    DV(ids);DV(pit);DV(dur);DV(pros);DV(h);DV(hd);DV(f0);DM(gb);DA(bd56);DA(art);
    DM(in_proj);DM(edw);DM(ew1);DM(ew2);DM(ddw);DM(dw1);DM(dw2);DM(pos);DM(out_v);DM(out_n);DM(dur_w);DM(f0_h);DM(f0_d);
    DM(dw);DM(w1);DM(w2);DM(prior_h);DM(prior_n);DM(prior_sh64);DM(prior_sn32);DA(alpha_prior);DA(alpha_pros);
    int cfg_[10]={M.c.D,M.c.eh,M.c.dh,M.c.ek,M.c.dk,M.c.ch,M.c.cn,M.c.n_phase,M.c.sep,M.has_spring_prior?2:M.has_prior};dmp("cfg",cfg_,10);
    DA(durb);DA(f0_tau);DA(mcep_mean);DA(glottal_phase);DA(f0_lin);DA(dur_lin);dmp("f0_bias",&M.f0_bias,1);std::fclose(DF);
'''+v)
open('ref/dump.cpp','w').write(s)
