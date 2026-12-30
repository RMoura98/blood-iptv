#define COBJMACROS
#define UNICODE
#define INITGUID
#include <windows.h>
#include <mfapi.h>
#include <mfmediaengine.h>
#include <mferror.h>
#include <mftransform.h>
#include <stdio.h>
static ULONG STDMETHODCALLTYPE ar(IMFMediaEngineNotify *t){(void)t;return 1;}
static HRESULT STDMETHODCALLTYPE qi(IMFMediaEngineNotify *t,REFIID r,void **o){if(IsEqualIID(r,&IID_IUnknown)||IsEqualIID(r,&IID_IMFMediaEngineNotify)){*o=t;return S_OK;}*o=0;return E_NOINTERFACE;}
static DWORD t0;
static HRESULT STDMETHODCALLTYPE ev(IMFMediaEngineNotify *t,DWORD e,DWORD_PTR a,DWORD b){(void)t;if(e!=MF_MEDIA_ENGINE_EVENT_TIMEUPDATE&&e!=MF_MEDIA_ENGINE_EVENT_PROGRESS)printf("  %5lu event %lu %lu %08lx\n",GetTickCount()-t0,e,(unsigned long)a,b);fflush(stdout);return S_OK;}
static IMFMediaEngineNotifyVtbl vt={qi,ar,ar,ev};static IMFMediaEngineNotify nt={&vt};
int main(int c,char **v){
  CoInitializeEx(0,COINIT_MULTITHREADED);printf("MFStartup %08lx\n",MFStartup(MF_VERSION,0));
  const GUID *g[3]={&MFVideoFormat_HEVC,&MFVideoFormat_MPEG2,&MFVideoFormat_H264};const char*gn[3]={"HEVC","MPEG2","H264"};
  for(int i=0;i<3;i++){MFT_REGISTER_TYPE_INFO in={MFMediaType_Video,*g[i]};IMFActivate**l=0;UINT32 n=0;HRESULT r=MFTEnumEx(MFT_CATEGORY_VIDEO_DECODER,MFT_ENUM_FLAG_SYNCMFT|MFT_ENUM_FLAG_ASYNCMFT|MFT_ENUM_FLAG_HARDWARE|MFT_ENUM_FLAG_LOCALMFT,&in,0,&l,&n);printf("decoders for %s: %u (%08lx)\n",gn[i],n,r);}
  WNDCLASSW wc={.lpfnWndProc=DefWindowProcW,.lpszClassName=L"p"};RegisterClassW(&wc);
  HWND w=CreateWindowExW(0,L"p",L"p",WS_OVERLAPPEDWINDOW|WS_VISIBLE,0,0,800,480,0,0,0,0);
  IMFMediaEngineClassFactory *f=0;HRESULT h=CoCreateInstance(&CLSID_MFMediaEngineClassFactory,0,CLSCTX_ALL,&IID_IMFMediaEngineClassFactory,(void**)&f);printf("factory %08lx\n",h);if(!f)return 1;
  for(int i=1;i<c;i++){
    IMFAttributes *a=0;MFCreateAttributes(&a,3);IMFAttributes_SetUnknown(a,&MF_MEDIA_ENGINE_CALLBACK,(IUnknown*)&nt);IMFAttributes_SetUINT64(a,&MF_MEDIA_ENGINE_PLAYBACK_HWND,(UINT64)w);
    IMFMediaEngine *e=0;t0=GetTickCount();h=IMFMediaEngineClassFactory_CreateInstance(f,0,a,&e);printf("=== %s create %08lx\n",v[i],h);if(!e)continue;
    WCHAR u[1024];MultiByteToWideChar(CP_UTF8,0,v[i],-1,u,1024);BSTR b=SysAllocString(u);
    IMFMediaEngine_SetMuted(e,TRUE);IMFMediaEngine_SetAutoPlay(e,TRUE);h=IMFMediaEngine_SetSource(e,b);printf("  source %08lx\n",h);IMFMediaEngine_Play(e);
    for(int k=0;k<9;k++){DWORD s=GetTickCount();MSG m;while(GetTickCount()-s<1000){while(PeekMessageW(&m,0,0,0,PM_REMOVE)){TranslateMessage(&m);DispatchMessageW(&m);}Sleep(10);}
      DWORD x=0,y=0;IMFMediaEngine_GetNativeVideoSize(e,&x,&y);IMFMediaError *er=0;IMFMediaEngine_GetError(e,&er);
      IMFMediaTimeRange *r=0;double q=0,z=0;IMFMediaEngine_GetSeekable(e,&r);if(r){if(IMFMediaTimeRange_GetLength(r)){IMFMediaTimeRange_GetStart(r,0,&q);IMFMediaTimeRange_GetEnd(r,0,&z);}IMFMediaTimeRange_Release(r);}
      printf("  t=%.2f ready=%u %lux%lu dur=%.1f seek=%.1f..%.1f err=%d %08lx\n",IMFMediaEngine_GetCurrentTime(e),IMFMediaEngine_GetReadyState(e),x,y,IMFMediaEngine_GetDuration(e),q,z,er?IMFMediaError_GetErrorCode(er):0,er?(unsigned long)IMFMediaError_GetExtendedErrorCode(er):0ul);fflush(stdout);}
    IMFMediaEngine_Shutdown(e);IMFMediaEngine_Release(e);
  }
  return 0;}
