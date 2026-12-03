// Both programs use EXACTLY this camera and the world plane y=0.
#include "camera.constants"
vec4 projectWorld(vec3 w, float aspect, float horizon){
    float d=CAM_Z-w.z;
    return vec4(FOCAL*w.x/aspect,horizon*d+FOCAL*(w.y-CAM_Y),1.0126*d-.20126,d);
}
vec3 waterHit(vec2 p,float horizon){
    float d=CAM_Y*FOCAL/max(.00015,horizon-p.y);
    return vec3(p.x*d/FOCAL,0.,CAM_Z-d);
}
