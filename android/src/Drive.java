package in.findmypark.motion;

import android.app.*;
import android.content.*;
import android.os.*;
import android.widget.*;
import android.Manifest;
import android.text.InputType;
import android.view.WindowManager;

public class Drive extends Activity {
    EditText pairing;
    TextView status;
    String[] permissions=Build.VERSION.SDK_INT>=33 ?
        new String[]{Manifest.permission.ACCESS_FINE_LOCATION,Manifest.permission.ACCESS_COARSE_LOCATION,Manifest.permission.POST_NOTIFICATIONS} :
        new String[]{Manifest.permission.ACCESS_FINE_LOCATION,Manifest.permission.ACCESS_COARSE_LOCATION};

    public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        ScrollView scroll=new ScrollView(this);
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad=(int)(24*getResources().getDisplayMetrics().density);
        box.setPadding(pad,3*pad,pad,2*pad);
        scroll.addView(box);
        TextView title=new TextView(this);
        title.setText("FindMyPark Drive");
        title.setTextColor(0xff116954);
        title.setTextSize(27);
        box.addView(title);
        TextView info=new TextView(this);
        info.setText("\nBefore driving, paste a code from your own FindMyPark parking details. GPS runs on this phone while the notification is active, even with the screen locked or this window closed. Only possible arrivals and departures are shared with your server under your account. No GPS coordinates are sent.\n\nStops on request, loss of service or after eight hours. GPS can affect battery life.\n");
        info.setTextSize(16);
        box.addView(info);
        pairing=new EditText(this);
        pairing.setSingleLine();
        pairing.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pairing.setHint("Paste pairing code");
        pairing.setSaveEnabled(false);
        pairing.setImportantForAutofill(2);
        box.addView(pairing);
        Button start=new Button(this);
        start.setText("Allow and start GPS sharing");
        start.setOnClickListener(v->requestPermissions(permissions,1));
        box.addView(start);
        Button stop=new Button(this);
        stop.setText("Stop detection");
        stop.setOnClickListener(v->{stopService(new Intent(this,Tracker.class));status.setText("Detection stopped.");});
        box.addView(stop);
        status=new TextView(this);
        box.addView(status);
        setContentView(scroll);
    }

    public void onRequestPermissionsResult(int request,String[] names,int[] results){
        super.onRequestPermissionsResult(request,names,results);
        for(String p:permissions)if(checkSelfPermission(p)!=0){status.setText("Precise location and notifications are required.");return;}
        String code=pairing.getText().toString().trim();
        if(!code.matches("(https://[A-Za-z0-9.-]+(:[0-9]+)?|http://127[.]0[.]0[.]1:3000)#[a-f0-9-]{36}[.][A-Za-z0-9_-]{43}")){
            status.setText("Use a code from an HTTPS server or the USB test server.");return;
        }
        if(Tracker.running){status.setText("Stop the existing session before pairing again.");return;}
        try{
            startForegroundService(new Intent(this,Tracker.class).putExtra("code",code));
            pairing.setText("");
            status.setText("Check the notification for the active area. If it disappears, tracking has stopped.");
        }catch(RuntimeException e){status.setText("Unable to start GPS. Check device settings.");}
    }
}
