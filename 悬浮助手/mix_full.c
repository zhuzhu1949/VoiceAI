// 192x400 premultiplied BGRA. Interpolate two neighboring poses and two mouth shapes.
#include <emmintrin.h>
static inline __m128i lerp16(__m128i a,__m128i b,__m128i w){
 return _mm_add_epi16(a,_mm_srai_epi16(_mm_add_epi16(_mm_mullo_epi16(_mm_sub_epi16(b,a),w),_mm_set1_epi16(32)),6));
}
__declspec(dllexport) void mix_full(void *out,const void *p,const void *q,const void *r,const void *s,int head,int mouth){
 const __m128i hx=_mm_set1_epi16(head),mx=_mm_set1_epi16(mouth),zero=_mm_setzero_si128();
 for(int i=0;i<192*400/4;i++){
  __m128i a=_mm_loadu_si128((const __m128i*)p+i),b=_mm_loadu_si128((const __m128i*)q+i);
  __m128i c=_mm_loadu_si128((const __m128i*)r+i),d=_mm_loadu_si128((const __m128i*)s+i);
  #define PART(U) lerp16(lerp16(U(a,zero),U(b,zero),hx),lerp16(U(c,zero),U(d,zero),hx),mx)
  __m128i low=PART(_mm_unpacklo_epi8),high=PART(_mm_unpackhi_epi8);
  _mm_storeu_si128((__m128i*)out+i,_mm_packus_epi16(low,high));
 }
}

