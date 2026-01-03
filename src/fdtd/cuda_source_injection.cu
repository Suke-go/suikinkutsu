/**
 * Task 4.1: 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･縺ｮ謾ｹ蝟・
 * 
 * Phase 1縺ｮMinnaert豕｢蠖｢繧堤ｵｱ蜷医＠縺溘た繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･繧貞ｮ溯｣・＠縺ｾ縺吶・
 * 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･縺ｯ蜿榊ｰ・ｒ驕ｿ縺代ｋ縺溘ａ縲｝_new = p_new + source_value 縺ｨ縺・≧譁ｹ豕輔ｒ菴ｿ逕ｨ縺励∪縺吶・ */

#include <cuda_runtime.h>
#include <cmath>

// source_value/source_values should be the additive source term [Pa] at the source cell.

/**
 * 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･繧ｫ繝ｼ繝阪Ν・亥腰荳髻ｳ貅撰ｼ・
 * 
 * 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕・ p_new = p_new + source_value
 * 縺薙ｌ縺ｫ繧医ｊ縲√た繝ｼ繧ｹ縺九ｉ縺ｮ蜿榊ｰ・′逋ｺ逕溘＠縺ｾ縺帙ｓ縲・
 * 
 * @param p_new: 谺｡縺ｮ繧ｿ繧､繝繧ｹ繝・ャ繝励・蝨ｧ蜉幢ｼ医ョ繝舌う繧ｹ繝｡繝｢繝ｪ縲（n/out・・
 * @param idx: 1谺｡蜈・う繝ｳ繝・ャ繧ｯ繧ｹ・・ + y*nx + z*nx*ny・・
 * @param source_value: 豕ｨ蜈･縺吶ｋ蛟､
 */
__global__ void inject_soft_source_kernel(
    float* __restrict__ p_new,
    int idx,
    float source_value
) {
    // 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･: p_new = p_new + source_value
    // 縺薙ｌ縺ｫ繧医ｊ縲√た繝ｼ繧ｹ菴咲ｽｮ縺ｧ縺ｮ蜿榊ｰ・′逋ｺ逕溘＠縺ｾ縺帙ｓ
    atomicAdd(&p_new[idx], source_value);
}

/**
 * 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･繧ｫ繝ｼ繝阪Ν・郁､・焚髻ｳ貅仙酔譎よｳｨ蜈･・・
 * 
 * 隍・焚縺ｮ髻ｳ貅舌ｒ荳蠎ｦ縺ｫ蜃ｦ逅・＠縺ｾ縺吶ょ推繧ｹ繝ｬ繝・ラ縺・縺､縺ｮ髻ｳ貅舌ｒ蜃ｦ逅・＠縺ｾ縺吶・
 * 
 * @param p_new: 谺｡縺ｮ繧ｿ繧､繝繧ｹ繝・ャ繝励・蝨ｧ蜉幢ｼ医ョ繝舌う繧ｹ繝｡繝｢繝ｪ縲（n/out・・
 * @param source_indices: 髻ｳ貅蝉ｽ咲ｽｮ縺ｮ1谺｡蜈・う繝ｳ繝・ャ繧ｯ繧ｹ驟榊・・医ョ繝舌う繧ｹ繝｡繝｢繝ｪ・・
 * @param source_values: 豕ｨ蜈･縺吶ｋ蛟､縺ｮ驟榊・・医ョ繝舌う繧ｹ繝｡繝｢繝ｪ・・
 * @param num_sources: 髻ｳ貅舌・謨ｰ
 */
__global__ void inject_multiple_soft_sources_kernel(
    float* __restrict__ p_new,
    const int* __restrict__ source_indices,
    const float* __restrict__ source_values,
    int num_sources
) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    
    if (idx < num_sources) {
        int source_idx = source_indices[idx];
        float source_value = source_values[idx];
        
        // 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･: p_new = p_new + source_value
        atomicAdd(&p_new[source_idx], source_value);
    }
}

/**
 * 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･繧ｫ繝ｼ繝阪Ν・域凾邉ｻ蛻励ョ繝ｼ繧ｿ蟇ｾ蠢懶ｼ・
 * 
 * 隍・焚縺ｮ髻ｳ貅舌↓蟇ｾ縺励※縲√◎繧後◇繧檎焚縺ｪ繧区凾邉ｻ蛻励ョ繝ｼ繧ｿ繧呈ｳｨ蜈･縺励∪縺吶・
 * 蜷・せ繝ｬ繝・ラ縺・縺､縺ｮ髻ｳ貅蝉ｽ咲ｽｮ繧貞・逅・＠縺ｾ縺吶・
 * 
 * @param p_new: 谺｡縺ｮ繧ｿ繧､繝繧ｹ繝・ャ繝励・蝨ｧ蜉幢ｼ医ョ繝舌う繧ｹ繝｡繝｢繝ｪ縲（n/out・・
 * @param source_indices: 髻ｳ貅蝉ｽ咲ｽｮ縺ｮ1谺｡蜈・う繝ｳ繝・ャ繧ｯ繧ｹ驟榊・・医ョ繝舌う繧ｹ繝｡繝｢繝ｪ・・
 * @param source_waveform_values: 迴ｾ蝨ｨ縺ｮ繧ｿ繧､繝繧ｹ繝・ャ繝励〒縺ｮ豕｢蠖｢蛟､縺ｮ驟榊・・医ョ繝舌う繧ｹ繝｡繝｢繝ｪ・・
 * @param num_sources: 髻ｳ貅舌・謨ｰ
 */
__global__ void inject_soft_sources_time_series_kernel(
    float* __restrict__ p_new,
    const int* __restrict__ source_indices,
    const float* __restrict__ source_waveform_values,
    int num_sources
) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    
    if (idx < num_sources) {
        int source_idx = source_indices[idx];
        float waveform_value = source_waveform_values[idx];
        
        // 繧ｽ繝輔ヨ繧ｽ繝ｼ繧ｹ豕ｨ蜈･: p_new = p_new + waveform_value
        atomicAdd(&p_new[source_idx], waveform_value);
    }
}

