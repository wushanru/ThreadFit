// ThreadFit / Cut. MIT. Experimental, optional module.
#pragma once
// One context per module. Do not call concurrently in the same instance.
// Use metres, +Z up, 60 ticks per second. Reacquire all pointers after
// topology edits or allocation. See README.md for enums and lifetimes.
#ifdef __cplusplus
extern "C" {
#endif
int cut_grid(int w,int h,float width,float height,float top,float gather);
int cut_line(float ax,float ay,float bx,float by,float rx,float ry,float rz,float ux,float uy,float uz);
int cut_continue(int track,float ax,float ay,float bx,float by,float rx,float ry,float rz,float ux,float uy,float uz);
int cut_count(int k);
const void* cut_view(int k);
int cut_step(float x,float y,float z);
int cut_rod(float x,float y,float z,float radius,float halfLength);
// contact=0 disables cloth-contacts, 1 standard (default), 2 precision.
// The optional precision preset uses 12 substeps and 8 iterations.
int cut_settings(int substeps,int iterations,int contact);
int cut_material(float gsm,float air,float tan,float damp,float friction,float gap_mm,float warp,float weft,float shear,float bend);
float cut_metric(int k);
int cut_grip(int k,float x,float y,float z);
int cut_release(void);
int cut_impulse(int k,float x,float y,float z);
int cut_stage(int n,int t);
int cut_import(void);
int cut_pin(int k,float x,float y,float z);
int cut_sleep(int on);
int cut_tool(float sharpness,float force);
int cut_resistance(float factor);
int cut_feed(float ax,float ay,float bx,float by,float rx,float ry,float rz,float ux,float uy,float uz,float seconds);
void cut_lift(void);
int cut_table(int cols,int rows,float width,float height);
int table_line(float x0,float y0,float x1,float y1);
int table_commit(void);
int table_take(int id);
int table_count(int k);
const void* table_view(int k);
#ifdef __cplusplus
}
#endif
