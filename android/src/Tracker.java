package in.findmypark.motion;

import android.app.*;
import android.content.*;
import android.location.*;
import android.os.*;
import android.widget.Toast;
import java.net.*;
import java.io.*;
import java.util.concurrent.*;
import org.json.JSONObject;

public class Tracker extends Service implements LocationListener {
    static volatile boolean running;
    final Motion motion=new Motion();
    final Handler handler=new Handler(Looper.getMainLooper());
    final ScheduledExecutorService worker=Executors.newSingleThreadScheduledExecutor();
    String endpoint,token,name;
    LocationManager gps;
    double lat,lon;
    NotificationManager notifications;
    public IBinder onBind(Intent intent){return null;}

    Notification notification(String message){
        PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,Tracker.class).setAction("stop"),PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this,"drive").setContentTitle("FindMyPark · GPS detection")
            .setSmallIcon(android.R.drawable.ic_menu_mylocation).setContentText(message)
            .setOngoing(true).addAction(new Notification.Action.Builder(null,"Stop",stop).build()).build();
    }

    public int onStartCommand(Intent intent,int flags,int startId){
        if(intent==null||"stop".equals(intent.getAction())){stopSelf();return START_NOT_STICKY;}
        if(running)return START_NOT_STICKY;
        String[] parts=intent.getStringExtra("code").split("#");
        endpoint=parts[0]+"/api/v1/mobility/background";
        token=parts[1];
        notifications=getSystemService(NotificationManager.class);
        notifications.createNotificationChannel(new NotificationChannel("drive","GPS session",NotificationManager.IMPORTANCE_LOW));
        if(!notifications.areNotificationsEnabled()||notifications.getNotificationChannel("drive").getImportance()==0){
            stopSelf();return START_NOT_STICKY;
        }
        startForeground(7,notification("Checking pairing…"));
        running=true;
        handler.postDelayed(()->stopSelf(),8*3600000L);
        worker.scheduleWithFixedDelay(()->send("check"),0,60,TimeUnit.SECONDS);
        return START_NOT_STICKY;
    }

    JSONObject post(String state)throws Exception{
        HttpURLConnection connection=(HttpURLConnection)new URL(endpoint).openConnection();
        try{
            connection.setInstanceFollowRedirects(false);
            connection.setConnectTimeout(8000);connection.setReadTimeout(8000);
            connection.setRequestMethod("POST");connection.setDoOutput(true);
            connection.setRequestProperty("Authorization","Bearer "+token);
            connection.setRequestProperty("Content-Type","application/json");
            try(OutputStream out=connection.getOutputStream()){
                out.write(new JSONObject().put("state",state).toString().getBytes("UTF-8"));
            }
            if(connection.getResponseCode()!=200)throw new IOException();
            try(BufferedReader reader=new BufferedReader(new InputStreamReader(connection.getInputStream(),"UTF-8"))){
                return new JSONObject(reader.readLine()).getJSONObject("site");
            }
        }finally{connection.disconnect();}
    }

    void send(String state){
        try{
            JSONObject site=post(state);
            handler.post(()->{
                if(worker.isShutdown())return;
                try{
                    if(!notifications.areNotificationsEnabled()||notifications.getNotificationChannel("drive").getImportance()==0){stopSelf();return;}
                    if(gps==null){
                        lat=site.getDouble("lat");lon=site.getDouble("lon");name=site.getString("name");
                        gps=getSystemService(LocationManager.class);
                        if(!gps.isProviderEnabled(LocationManager.GPS_PROVIDER))throw new IllegalStateException();
                        gps.requestLocationUpdates(LocationManager.GPS_PROVIDER,5000L,0f,this);
                        notifications.notify(7,notification("Monitoring near "+name));
                    }
                    if(!"check".equals(state))notifications.notify(7,notification("Possible "+("left".equals(state)?"departure":"arrival")+" · "+name));
                }catch(Exception e){fail();}
            });
        }catch(Exception e){handler.post(this::fail);}
    }

    void fail(){
        if(worker.isShutdown())return;
        Toast.makeText(this,"Detection stopped. Check pairing, connection and GPS.",Toast.LENGTH_LONG).show();
        stopSelf();
    }
    public void onLocationChanged(Location location){
        long elapsed=location.getElapsedRealtimeNanos()/1000000000L;
        long age=SystemClock.elapsedRealtime()/1000-elapsed;
        if(age<0||age>15||!location.hasAccuracy()||worker.isShutdown())return;
        String event=motion.update((location.getLongitude()-lon)*111195*Math.cos(Math.toRadians(lat)),
            (location.getLatitude()-lat)*111195,location.getAccuracy(),elapsed);
        if(event!=null)worker.execute(()->send(event));
    }
    public void onProviderDisabled(String provider){fail();}
    public void onProviderEnabled(String provider){}
    public void onStatusChanged(String provider,int status,Bundle extras){}
    public void onDestroy(){
        running=false;
        handler.removeCallbacksAndMessages(null);
        if(gps!=null)gps.removeUpdates(this);
        worker.shutdownNow();
        if(token!=null)new Thread(()->{try{post("stop");}catch(Exception ignored){}}).start();
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
