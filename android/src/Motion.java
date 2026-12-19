package in.findmypark.motion;

// Times are monotonic seconds. Distances are metres.
final class Motion {
    long previous=-1,drive=-1000,anchor=-1;
    double x,y,ax,ay;
    int moving;
    boolean parked;
    String update(double nx,double ny,double accuracy,long t){
        if(!Double.isFinite(nx+ny+accuracy)||accuracy<=0||accuracy>20)return null;
        long gap=t-previous;
        if(previous>=0&&gap<4)return null;
        double radius=Math.hypot(nx,ny),old=Math.hypot(x,y);
        double speed=gap>0?Math.hypot(nx-x,ny-y)/gap:0;
        boolean reset=previous<0||gap>30||speed>45;
        previous=t;x=nx;y=ny;
        if(reset){anchor=-1;moving=0;drive=-1000;return null;}
        moving=speed>=5?moving+1:0;
        if(moving>=2&&radius<350)drive=t;
        if(parked){
            if(radius<=55)anchor=t;
            if(moving>=2&&radius>130&&radius>old&&anchor>=0&&t-anchor<120){
                parked=false;anchor=-1;drive=-1000;return "left";
            }
            return null;
        }
        if(radius>55||speed>2||t-drive>300){anchor=-1;return null;}
        if(anchor<0||Math.hypot(nx-ax,ny-ay)>20){anchor=t;ax=nx;ay=ny;}
        if(t-anchor>=180){parked=true;anchor=t;return "parked";}
        return null;
    }
}
