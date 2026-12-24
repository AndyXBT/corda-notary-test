import java.sql.Driver;
import java.sql.SQLException;
import java.util.Hashtable;
import java.util.Properties;
import javax.sql.ConnectionPoolDataSource;
import javax.sql.DataSource;
import javax.sql.XADataSource;
import org.osgi.framework.BundleActivator;
import org.osgi.framework.BundleContext;
import org.osgi.service.jdbc.DataSourceFactory;
import org.postgresql.ds.PGSimpleDataSource;

/** Registers the distribution's PostgreSQL driver as an OSGi JDBC DataSourceFactory. */
public class PgActivator implements BundleActivator, DataSourceFactory {
    public void start(BundleContext ctx) {
        Hashtable<String, Object> p = new Hashtable<>();
        p.put(OSGI_JDBC_DRIVER_CLASS, "org.postgresql.Driver");
        p.put(OSGI_JDBC_DRIVER_NAME, "PostgreSQL JDBC Driver");
        ctx.registerService(DataSourceFactory.class, this, p);
    }
    public void stop(BundleContext ctx) {}
    public DataSource createDataSource(Properties props) throws SQLException {
        PGSimpleDataSource ds = new PGSimpleDataSource();
        if (props != null) {
            if (props.getProperty(JDBC_URL) != null) ds.setUrl(props.getProperty(JDBC_URL));
            if (props.getProperty(JDBC_USER) != null) ds.setUser(props.getProperty(JDBC_USER));
            if (props.getProperty(JDBC_PASSWORD) != null) ds.setPassword(props.getProperty(JDBC_PASSWORD));
        }
        return ds;
    }
    public Driver createDriver(Properties props) { return new org.postgresql.Driver(); }
    public ConnectionPoolDataSource createConnectionPoolDataSource(Properties props) throws SQLException { throw new SQLException("not supported"); }
    public XADataSource createXADataSource(Properties props) throws SQLException { throw new SQLException("not supported"); }
}
