package in.findmypark.motion;
public final class MotionTest {
 public static void main(String[] args){
  Motion m=new Motion();
  long time=100;
  for(int x:new int[]{180,110,40})assert m.update(x,0,5,time+=10)==null;
  for(int i=0;i<18;i++)assert m.update(40,0,5,time+=10)==null;
  assert "parked".equals(m.update(40,0,5,time+=10));
  for(int x=50;x<=180;x+=10)assert m.update(x,0,5,time+=10)==null;
  for(int x=170;x>=30;x-=10)assert m.update(x,0,5,time+=10)==null;
  assert m.update(90,0,5,time+=10)==null;
  assert "left".equals(m.update(160,0,5,time+=10));
  assert m.update(240,0,5,time+=10)==null;
  m=new Motion();
  for(int x:new int[]{180,110,40})assert m.update(x,0,5,time+=10)==null;
  time+=60;
  for(int i=0;i<40;i++){
   assert m.update(40,0,5,time+=10)==null;
   assert m.update(180,0,80,time+=10)==null;
  }
  System.out.println("Motion assertions passed");
 }
}
